from __future__ import annotations

import threading
from dataclasses import dataclass
from pathlib import Path
from queue import Queue, Empty
from typing import List, Optional, Sequence

import tkinter as tk
from tkinter import filedialog, messagebox

try:
    import customtkinter as ctk
except Exception as e:  # pragma: no cover
    raise RuntimeError(
        "Не удалось импортировать customtkinter. Установите зависимости: pip install -r requirements.txt"
    ) from e

from converter import ConversionResult, convert_file_auto_output
from utils import SUPPORTED_TARGET_VERSIONS, collect_xml_from_folder, normalize_paths, open_in_file_manager, summarize_statuses


@dataclass(frozen=True)
class _JobEvent:
    kind: str  # "log" | "status" | "done"
    text: str


class App(ctk.CTk):
    def __init__(self) -> None:
        super().__init__()

        ctk.set_appearance_mode("Light")
        ctk.set_default_color_theme("blue")

        self.title("Конвертер XML отчетов НДС")
        self.geometry("980x720")
        self.minsize(900, 650)

        self._selected_files: List[str] = []
        self._output_dir: Optional[str] = None
        self._last_result_dir: Optional[str] = None

        self._event_q: "Queue[_JobEvent]" = Queue()
        self._worker: Optional[threading.Thread] = None
        self._is_working = False

        self._build_ui()
        self._poll_events()

    # ---------------- UI ----------------

    def _build_ui(self) -> None:
        root = ctk.CTkFrame(self)
        root.pack(fill="both", expand=True, padx=14, pady=14)

        title = ctk.CTkLabel(root, text="Конвертер XML отчетов НДС", font=ctk.CTkFont(size=20, weight="bold"))
        title.pack(anchor="w")

        subtitle = ctk.CTkLabel(
            root,
            text="Поддерживаемые преобразования: 5.06 -> 5.11 / 5.12 / 5.13",
            text_color="#444444",
        )
        subtitle.pack(anchor="w", pady=(2, 12))

        top = ctk.CTkFrame(root)
        top.pack(fill="x")

        # Источник
        src = ctk.CTkFrame(top)
        src.pack(side="left", fill="both", expand=True, padx=(0, 10))

        ctk.CTkLabel(src, text="Источник", font=ctk.CTkFont(size=14, weight="bold")).pack(anchor="w", padx=10, pady=(10, 6))

        btns = ctk.CTkFrame(src)
        btns.pack(fill="x", padx=10, pady=(0, 10))
        btns.grid_columnconfigure((0, 1, 2), weight=1, uniform="a")

        ctk.CTkButton(btns, text="Выбрать файл", command=self._pick_one).grid(row=0, column=0, sticky="ew", padx=(0, 8))
        ctk.CTkButton(btns, text="Выбрать несколько файлов", command=self._pick_many).grid(row=0, column=1, sticky="ew", padx=(0, 8))
        ctk.CTkButton(btns, text="Выбрать папку", command=self._pick_folder).grid(row=0, column=2, sticky="ew")

        # Целевая версия
        tgt = ctk.CTkFrame(top)
        tgt.pack(side="right", fill="y")
        ctk.CTkLabel(tgt, text="Целевой формат", font=ctk.CTkFont(size=14, weight="bold")).pack(anchor="w", padx=10, pady=(10, 6))

        self._target_var = tk.StringVar(value=SUPPORTED_TARGET_VERSIONS[0])
        for v in SUPPORTED_TARGET_VERSIONS:
            ctk.CTkRadioButton(tgt, text=v, value=v, variable=self._target_var).pack(anchor="w", padx=12, pady=2)

        # Список файлов
        mid = ctk.CTkFrame(root)
        mid.pack(fill="both", expand=True, pady=(12, 10))
        mid.grid_columnconfigure(0, weight=1)
        mid.grid_rowconfigure(1, weight=1)

        ctk.CTkLabel(mid, text="Выбранные файлы", font=ctk.CTkFont(size=14, weight="bold")).grid(row=0, column=0, sticky="w", padx=10, pady=(10, 6))

        self._files_box = ctk.CTkTextbox(mid, height=220, wrap="none")
        self._files_box.grid(row=1, column=0, sticky="nsew", padx=10, pady=(0, 10))
        self._files_box.configure(state="disabled")

        # Вывод
        out = ctk.CTkFrame(root)
        out.pack(fill="x", pady=(0, 10))
        out.grid_columnconfigure(1, weight=1)

        ctk.CTkLabel(out, text="Папка результата", font=ctk.CTkFont(size=14, weight="bold")).grid(row=0, column=0, sticky="w", padx=10, pady=(10, 6))

        self._out_entry_var = tk.StringVar(value="(по умолчанию: рядом с исходными файлами)")
        out_entry = ctk.CTkEntry(out, textvariable=self._out_entry_var)
        out_entry.grid(row=0, column=1, sticky="ew", padx=(0, 10), pady=(10, 6))

        out_btns = ctk.CTkFrame(out, fg_color="transparent")
        out_btns.grid(row=0, column=2, sticky="e", padx=10, pady=(10, 6))
        ctk.CTkButton(out_btns, text="Выбрать папку", width=140, command=self._pick_output_dir).pack(side="left", padx=(0, 8))
        ctk.CTkButton(out_btns, text="Сброс", width=90, command=self._reset_output_dir).pack(side="left")

        # Действия
        actions = ctk.CTkFrame(root)
        actions.pack(fill="x", pady=(0, 10))
        actions.grid_columnconfigure(0, weight=1)
        actions.grid_columnconfigure(1, weight=0)

        self._convert_btn = ctk.CTkButton(actions, text="Конвертировать", height=38, command=self._start_convert)
        self._convert_btn.grid(row=0, column=0, sticky="ew", padx=10, pady=10)

        self._open_btn = ctk.CTkButton(actions, text="Открыть папку с результатом", height=38, width=260, command=self._open_results)
        self._open_btn.grid(row=0, column=1, sticky="e", padx=10, pady=10)

        # Лог + статус
        bottom = ctk.CTkFrame(root)
        bottom.pack(fill="both", expand=True)
        bottom.grid_columnconfigure(0, weight=1)
        bottom.grid_rowconfigure(1, weight=1)

        status_row = ctk.CTkFrame(bottom, fg_color="transparent")
        status_row.grid(row=0, column=0, sticky="ew", padx=10, pady=(10, 6))
        status_row.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(status_row, text="Лог выполнения", font=ctk.CTkFont(size=14, weight="bold")).grid(row=0, column=0, sticky="w")
        self._status_var = tk.StringVar(value="Готов")
        self._status_label = ctk.CTkLabel(status_row, textvariable=self._status_var, text_color="#1f6aa5")
        self._status_label.grid(row=0, column=1, sticky="e")

        self._log_box = ctk.CTkTextbox(bottom, wrap="word")
        self._log_box.grid(row=1, column=0, sticky="nsew", padx=10, pady=(0, 10))
        self._log_box.configure(state="disabled")

        self._update_files_box()

    # ---------------- Selection ----------------

    def _pick_one(self) -> None:
        path = filedialog.askopenfilename(title="Выберите XML-файл", filetypes=[("XML файлы", "*.xml"), ("Все файлы", "*.*")])
        if not path:
            return
        self._set_files([path])

    def _pick_many(self) -> None:
        paths = filedialog.askopenfilenames(title="Выберите XML-файлы", filetypes=[("XML файлы", "*.xml"), ("Все файлы", "*.*")])
        if not paths:
            return
        self._set_files(list(paths))

    def _pick_folder(self) -> None:
        folder = filedialog.askdirectory(title="Выберите папку с XML")
        if not folder:
            return
        files = collect_xml_from_folder(folder)
        if not files:
            messagebox.showinfo("Папка пуста", "В выбранной папке не найдено XML-файлов.")
        self._set_files(files)

    def _set_files(self, paths: Sequence[str]) -> None:
        self._selected_files = normalize_paths(paths)
        self._update_files_box()
        self._last_result_dir = None
        self._log_clear()
        if self._selected_files:
            self._log(f"Выбрано файлов: {len(self._selected_files)}")
        else:
            self._log("Файлы не выбраны.")

    def _update_files_box(self) -> None:
        self._files_box.configure(state="normal")
        self._files_box.delete("1.0", "end")
        if not self._selected_files:
            self._files_box.insert("end", "(файлы не выбраны)\n")
        else:
            for p in self._selected_files:
                self._files_box.insert("end", f"{p}\n")
        self._files_box.configure(state="disabled")

    def _pick_output_dir(self) -> None:
        folder = filedialog.askdirectory(title="Выберите папку для результатов")
        if not folder:
            return
        self._output_dir = str(Path(folder).resolve())
        self._out_entry_var.set(self._output_dir)

    def _reset_output_dir(self) -> None:
        self._output_dir = None
        self._out_entry_var.set("(по умолчанию: рядом с исходными файлами)")

    # ---------------- Logging ----------------

    def _log(self, text: str) -> None:
        self._log_box.configure(state="normal")
        self._log_box.insert("end", text.rstrip() + "\n")
        self._log_box.see("end")
        self._log_box.configure(state="disabled")

    def _log_clear(self) -> None:
        self._log_box.configure(state="normal")
        self._log_box.delete("1.0", "end")
        self._log_box.configure(state="disabled")

    def _set_status(self, text: str, color: Optional[str] = None) -> None:
        self._status_var.set(text)
        if color is not None:
            self._status_label.configure(text_color=color)

    # ---------------- Convert ----------------

    def _start_convert(self) -> None:
        if self._is_working:
            return

        if not self._selected_files:
            messagebox.showwarning("Нет файлов", "Сначала выберите XML-файлы.")
            return

        target = self._target_var.get().strip()
        if target not in SUPPORTED_TARGET_VERSIONS:
            messagebox.showerror("Ошибка", "Выберите корректный целевой формат.")
            return

        self._log_clear()
        self._set_status("Обработка...", color="#b36b00")
        self._convert_btn.configure(state="disabled")
        self._open_btn.configure(state="disabled")

        self._is_working = True
        self._worker = threading.Thread(
            target=self._worker_run,
            args=(list(self._selected_files), target, self._output_dir),
            daemon=True,
        )
        self._worker.start()

    def _worker_run(self, files: List[str], target: str, output_dir: Optional[str]) -> None:
        statuses: List[str] = []
        last_dir: Optional[str] = None

        self._event_q.put(_JobEvent("log", f"Старт конвертации. Целевой формат: {target}"))
        if output_dir:
            self._event_q.put(_JobEvent("log", f"Папка результата: {output_dir}"))
        else:
            self._event_q.put(_JobEvent("log", "Папка результата: рядом с исходными файлами"))

        for idx, f in enumerate(files, start=1):
            self._event_q.put(_JobEvent("status", f"Обработка... ({idx}/{len(files)})"))
            res = convert_file_auto_output(input_path=f, target_version=target, output_dir=output_dir)
            statuses.append(res.status)

            if res.status == "success":
                last_dir = str(Path(res.output_file or "").parent) if res.output_file else last_dir
                self._event_q.put(_JobEvent("log", f"[OK] {Path(res.source_file).name} -> {Path(res.output_file or '').name}"))
            elif res.status == "skipped":
                self._event_q.put(_JobEvent("log", f"[SKIP] {Path(res.source_file).name}: {res.message}"))
            else:
                self._event_q.put(_JobEvent("log", f"[ERR] {Path(res.source_file).name}: {res.message}"))

        summ = summarize_statuses(statuses)
        self._event_q.put(_JobEvent("log", ""))
        self._event_q.put(_JobEvent("log", f"Итог: успешно={summ.success}, ошибки={summ.failed}, пропущено={summ.skipped}"))
        self._event_q.put(_JobEvent("done", last_dir or (output_dir or "")))

    def _poll_events(self) -> None:
        try:
            while True:
                ev = self._event_q.get_nowait()
                if ev.kind == "log":
                    self._log(ev.text)
                elif ev.kind == "status":
                    self._set_status(ev.text, color="#b36b00")
                elif ev.kind == "done":
                    self._is_working = False
                    self._convert_btn.configure(state="normal")
                    self._open_btn.configure(state="normal")
                    self._last_result_dir = ev.text or None
                    self._set_status("Завершено", color="#1a7f37")
        except Empty:
            pass

        self.after(120, self._poll_events)

    def _open_results(self) -> None:
        if self._is_working:
            return
        if self._last_result_dir:
            try:
                open_in_file_manager(self._last_result_dir)
            except Exception:
                messagebox.showerror("Ошибка", "Не удалось открыть папку результата.")
            return

        # Если еще не было конвертации — открываем папку первого выбранного файла (или выбранный output_dir).
        try:
            if self._output_dir:
                open_in_file_manager(self._output_dir)
            elif self._selected_files:
                open_in_file_manager(self._selected_files[0])
            else:
                messagebox.showinfo("Нет данных", "Сначала выберите файлы или выполните конвертацию.")
        except Exception:
            messagebox.showerror("Ошибка", "Не удалось открыть папку.")

