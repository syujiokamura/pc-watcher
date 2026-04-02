"""Main settings panel for configuring and controlling watch regions."""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk, messagebox, filedialog
from typing import TYPE_CHECKING
from uuid import UUID

if TYPE_CHECKING:
    from pc_watcher.domain.events import MonitoringStarted, MonitoringStopped
    from pc_watcher.ui.app import Application


class MainPanel(ttk.Frame):
    def __init__(self, parent: tk.Widget, app: Application):
        super().__init__(parent)
        self._app = app
        self._region_id: UUID | None = None
        self._ui_action = False
        self._build_ui()

        from pc_watcher.ui.region_overlay import RegionOverlay
        self._overlay = RegionOverlay(self._app.root)

        # Auto-load saved region on startup
        self._auto_load_region()

    def _build_ui(self):
        # Region selection
        sel_frame = ttk.LabelFrame(self, text="Region", padding=8)
        sel_frame.pack(fill=tk.X, padx=8, pady=4)

        self._btn_select = ttk.Button(sel_frame, text="Select Region", command=self._on_select_region)
        self._btn_select.pack(side=tk.LEFT, padx=4)

        self._lbl_region = ttk.Label(sel_frame, text="No region selected")
        self._lbl_region.pack(side=tk.LEFT, padx=8)

        # Save / Import
        save_frame = ttk.LabelFrame(self, text="Save / Import", padding=8)
        save_frame.pack(fill=tk.X, padx=8, pady=4)

        self._btn_save = ttk.Button(save_frame, text="Save", command=self._on_save)
        self._btn_save.pack(side=tk.LEFT, padx=4)

        self._btn_import = ttk.Button(save_frame, text="Import", command=self._on_import)
        self._btn_import.pack(side=tk.LEFT, padx=4)

        # Settings
        cfg_frame = ttk.LabelFrame(self, text="Settings", padding=8)
        cfg_frame.pack(fill=tk.X, padx=8, pady=4)

        ttk.Label(cfg_frame, text="Name:").grid(row=0, column=0, sticky=tk.W, padx=4, pady=2)
        self._entry_name = ttk.Entry(cfg_frame, width=20)
        self._entry_name.insert(0, "Region 1")
        self._entry_name.grid(row=0, column=1, sticky=tk.W, padx=4, pady=2)

        ttk.Label(cfg_frame, text="Threshold (%):").grid(row=1, column=0, sticky=tk.W, padx=4, pady=2)
        self._var_threshold = tk.DoubleVar(value=5.0)
        self._spin_threshold = ttk.Spinbox(
            cfg_frame, from_=0.1, to=100.0, increment=0.5,
            textvariable=self._var_threshold, width=8,
        )
        self._spin_threshold.grid(row=1, column=1, sticky=tk.W, padx=4, pady=2)

        ttk.Label(cfg_frame, text="Interval (min):").grid(row=2, column=0, sticky=tk.W, padx=4, pady=2)
        self._var_interval = tk.DoubleVar(value=3.0)
        self._spin_interval = ttk.Spinbox(
            cfg_frame, from_=0.1, to=30.0, increment=0.5,
            textvariable=self._var_interval, width=8,
        )
        self._spin_interval.grid(row=2, column=1, sticky=tk.W, padx=4, pady=2)

        ttk.Label(cfg_frame, text="Reference Image:").grid(row=3, column=0, sticky=tk.W, padx=4, pady=2)
        ref_frame = ttk.Frame(cfg_frame)
        ref_frame.grid(row=3, column=1, sticky=tk.W, padx=4, pady=2)
        self._var_ref_image = tk.StringVar(value="")
        self._entry_ref_image = ttk.Entry(ref_frame, textvariable=self._var_ref_image, width=20, state="readonly")
        self._entry_ref_image.pack(side=tk.LEFT)
        self._btn_ref_browse = ttk.Button(ref_frame, text="...", width=3, command=self._on_browse_ref_image)
        self._btn_ref_browse.pack(side=tk.LEFT, padx=2)
        self._btn_ref_clear = ttk.Button(ref_frame, text="Clear", width=5, command=self._on_clear_ref_image)
        self._btn_ref_clear.pack(side=tk.LEFT, padx=2)

        # Control buttons
        ctrl_frame = ttk.Frame(self, padding=8)
        ctrl_frame.pack(fill=tk.X, padx=8, pady=4)

        self._btn_start = ttk.Button(ctrl_frame, text="Start", command=self._on_start, state=tk.DISABLED)
        self._btn_start.pack(side=tk.LEFT, padx=4)

        self._btn_stop = ttk.Button(ctrl_frame, text="Stop", command=self._on_stop, state=tk.DISABLED)
        self._btn_stop.pack(side=tk.LEFT, padx=4)

        # Status
        self._lbl_status = ttk.Label(self, text="Status: Idle", foreground="gray")
        self._lbl_status.pack(padx=12, pady=4, anchor=tk.W)

    def _on_select_region(self):
        self._app.root.withdraw()
        from pc_watcher.ui.region_selector import RegionSelector, SelectedRegion

        def on_done(region: SelectedRegion):
            self._app.root.after(100, lambda: self._apply_region(region))

        selector = RegionSelector(self._app.root, on_selected=on_done)
        selector.show()
        self._app.root.deiconify()

    def _apply_region(self, region):
        self._selected_area = region
        self._lbl_region.config(
            text=f"x={region.x}, y={region.y}, {region.width}x{region.height}"
        )
        self._btn_start.config(state=tk.NORMAL)
        self._overlay.show(region.x, region.y, region.width, region.height)

    def _on_browse_ref_image(self):
        path = filedialog.askopenfilename(
            title="Select Reference Image",
            filetypes=[("Image files", "*.png *.jpg *.jpeg *.bmp"), ("All files", "*.*")],
        )
        if path:
            self._var_ref_image.set(path)

    def _on_clear_ref_image(self):
        self._var_ref_image.set("")

    def _build_config(self):
        from pc_watcher.application.dtos import RegionConfig

        area = self._selected_area
        return RegionConfig(
            name=self._entry_name.get() or "Region",
            x=area.x,
            y=area.y,
            width=area.width,
            height=area.height,
            threshold_pct=self._var_threshold.get(),
            interval_sec=self._var_interval.get() * 60,
            reference_image_path=self._var_ref_image.get(),
        )

    def _apply_config(self, config):
        from pc_watcher.ui.region_selector import SelectedRegion

        self._selected_area = SelectedRegion(
            x=config.x, y=config.y, width=config.width, height=config.height,
        )
        self._lbl_region.config(
            text=f"x={config.x}, y={config.y}, {config.width}x{config.height}"
        )
        self._entry_name.delete(0, tk.END)
        self._entry_name.insert(0, config.name)
        self._var_threshold.set(config.threshold_pct)
        self._var_interval.set(config.interval_sec / 60)
        self._var_ref_image.set(config.reference_image_path or "")
        self._btn_start.config(state=tk.NORMAL)
        self._overlay.show(config.x, config.y, config.width, config.height)

    def _on_start(self):
        if not hasattr(self, "_selected_area"):
            messagebox.showwarning("No Region", "Please select a region first.")
            return

        config = self._build_config()

        try:
            self._ui_action = True
            # Auto-save current region for next startup
            self._app.region_store.save_one(config)

            status = self._app.monitoring_service.add_region(config)
            self._region_id = status.id
            self._app.monitoring_service.start_watching(status.id)
            self._btn_start.config(state=tk.DISABLED)
            self._btn_stop.config(state=tk.NORMAL)
            self._btn_select.config(state=tk.DISABLED)
            self._overlay.hide()
            self._lbl_status.config(text="Status: Monitoring...", foreground="green")
        except ValueError as e:
            messagebox.showerror("Invalid Config", str(e))
        finally:
            self._ui_action = False

    def _on_stop(self):
        if self._region_id:
            self._ui_action = True
            self._app.monitoring_service.stop_watching(self._region_id)
            self._app.monitoring_service.remove_region(self._region_id)
            self._ui_action = False
            self._region_id = None
            self._btn_start.config(state=tk.NORMAL)
            self._btn_stop.config(state=tk.DISABLED)
            self._btn_select.config(state=tk.NORMAL)
            if hasattr(self, "_selected_area"):
                area = self._selected_area
                self._lbl_status.config(
                    text=f"Status: Stopped  (x={area.x}, y={area.y}, {area.width}x{area.height})",
                    foreground="gray",
                )
                self._overlay.show(area.x, area.y, area.width, area.height)
            else:
                self._lbl_status.config(text="Status: Stopped", foreground="gray")

    # --- Remote event handlers (Slack Bot etc.) ---

    def on_monitoring_stopped(self, event: MonitoringStopped):
        if self._ui_action:
            return
        self._app.root.after(0, self._sync_ui_from_service)

    def on_monitoring_started(self, event: MonitoringStarted):
        if self._ui_action:
            return
        self._app.root.after(0, self._sync_ui_from_service)

    def _sync_ui_from_service(self):
        regions = self._app.monitoring_service.list_regions()
        active = [r for r in regions if r.is_active]

        if active:
            r = active[0]
            self._region_id = r.id
            self._btn_start.config(state=tk.DISABLED)
            self._btn_stop.config(state=tk.NORMAL)
            self._btn_select.config(state=tk.DISABLED)
            self._lbl_status.config(text=f"Status: Monitoring... ({r.name})", foreground="green")
        else:
            self._region_id = None
            self._btn_start.config(state=tk.NORMAL if hasattr(self, "_selected_area") else tk.DISABLED)
            self._btn_stop.config(state=tk.DISABLED)
            self._btn_select.config(state=tk.NORMAL)
            self._lbl_status.config(text="Status: Stopped (remote)", foreground="orange")

    # --- Save / Import ---

    def _on_save(self):
        if not hasattr(self, "_selected_area"):
            messagebox.showwarning("No Region", "Please select a region first.")
            return

        path = filedialog.asksaveasfilename(
            title="Save Config File",
            defaultextension=".json",
            filetypes=[("JSON files", "*.json"), ("All files", "*.*")],
        )
        if not path:
            return

        import json
        from dataclasses import asdict

        config = self._build_config()
        with open(path, "w", encoding="utf-8") as f:
            json.dump(asdict(config), f, indent=2, ensure_ascii=False)

    def _on_import(self):
        path = filedialog.askopenfilename(
            title="Import Config File",
            filetypes=[("JSON files", "*.json"), ("All files", "*.*")],
        )
        if not path:
            return

        import json
        from pc_watcher.application.dtos import RegionConfig

        try:
            with open(path, encoding="utf-8") as f:
                data = json.load(f)
            if isinstance(data, list):
                if not data:
                    messagebox.showinfo("Import", "No regions found in the file.")
                    return
                data = data[0]
            config = RegionConfig(**data)
        except (json.JSONDecodeError, TypeError, KeyError) as e:
            messagebox.showerror("Import Error", f"Invalid config file:\n{e}")
            return

        self._app.region_store.save_one(config)
        self._apply_config(config)

    def _auto_load_region(self):
        config = self._app.region_store.load_one()
        if config:
            self._apply_config(config)
