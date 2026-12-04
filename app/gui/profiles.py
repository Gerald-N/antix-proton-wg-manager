"""VPN Profiles page: list with inline connect/disconnect buttons."""
from __future__ import annotations

import gi
gi.require_version("Gtk", "3.0")
from gi.repository import Gtk

ROW_NAME_ATTR = "_profile_name"

_DOT_CLASS = {
    "disconnected": "dim-label",
    "connecting":   "warning",
    "disconnecting":"warning",
    "connected":    "success",
    "error":        "error",
}
_DOT_TEXT = "●"

class ProfilesPage(Gtk.Box):
    def __init__(self) -> None:
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        self.set_border_width(24)

        # --- Status row ---
        status_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        status_box.set_halign(Gtk.Align.START)
        self._dot = Gtk.Label(label=_DOT_TEXT)
        self._dot.get_style_context().add_class(_DOT_CLASS["disconnected"])
        status_box.pack_start(self._dot, False, False, 0)
        self._status_label = Gtk.Label(label="Disconnected")
        status_box.pack_start(self._status_label, False, False, 0)
        self.pack_start(status_box, False, False, 0)

        # --- Header row ---
        header_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        self._load_btn = Gtk.Button(label="Refresh Profiles")
        self._load_btn.connect("clicked", lambda _b: self._on_load_clicked())
        header_box.pack_start(self._load_btn, False, False, 0)
        
        self._error_label = Gtk.Label()
        self._error_label.set_halign(Gtk.Align.START)
        self._error_label.set_line_wrap(True)
        self._error_label.get_style_context().add_class("error")
        self._error_label.hide()
        header_box.pack_start(self._error_label, True, True, 0)
        self.pack_start(header_box, False, False, 0)

        # --- List ---
        self._listbox = Gtk.ListBox()
        self._listbox.set_selection_mode(Gtk.SelectionMode.NONE) # No selection needed now
        
        scroller = Gtk.ScrolledWindow()
        scroller.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        scroller.set_vexpand(True)
        scroller.set_hexpand(True)
        scroller.add(self._listbox)
        scroller.set_shadow_type(Gtk.ShadowType.IN)
        self.pack_start(scroller, True, True, 0)
        
        self._empty_label = Gtk.Label(label="No profiles loaded.")
        self._empty_label.get_style_context().add_class("dim-label")
        self._empty_label.set_margin_top(24)
        self._listbox.set_placeholder(self._empty_label)

        # --- Callbacks ---
        self._on_connect_cb = None
        self._on_disconnect_cb = None
        self._on_load_cb = None
        self._active_profile = None
        self._current_state = "disconnected"

    # --- Public API ---
    def set_profiles(self, names: list[str]) -> None:
        for child in list(self._listbox.get_children()):
            self._listbox.remove(child)
        for name in names:
            self._append_row(name)

    def set_status(self, state: str, detail: str = "", active_profile: str | None = None) -> None:
        if state not in _DOT_CLASS:
            state = "disconnected"
        self._current_state = state
        
        # If we know the active interface, highlight it
        if active_profile:
            self._active_profile = active_profile
            
        ctx = self._dot.get_style_context()
        for cls in set(_DOT_CLASS.values()):
            ctx.remove_class(cls)
        ctx.add_class(_DOT_CLASS[state])
        
        text = state.capitalize()
        if detail:
            text = f"{text} — {detail}"
        self._status_label.set_text(text)
        
        self._refresh_row_buttons()

    def set_load_enabled(self, enabled: bool) -> None:
        self._load_btn.set_sensitive(enabled)
        self._load_btn.set_label("Refresh Profiles" if enabled else "Loading...")

    def show_error(self, msg: str | None) -> None:
        if msg:
            self._error_label.set_text(msg)
            self._error_label.show()
        else:
            self._error_label.hide()

    def on_load_requested(self, cb) -> None:
        self._on_load_cb = cb

    def on_connect_requested(self, cb) -> None:
        self._on_connect_cb = cb

    def on_disconnect_requested(self, cb) -> None:
        self._on_disconnect_cb = cb

    # --- Internal ---
    def _append_row(self, name: str) -> None:
        row = Gtk.ListBoxRow()
        setattr(row, ROW_NAME_ATTR, name)
        
        box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        box.set_margin_top(4)
        box.set_margin_bottom(4)
        box.set_margin_start(8)
        box.set_margin_end(8)

        label = Gtk.Label(label=name)
        label.set_xalign(0.0)
        label.set_hexpand(True)
        box.pack_start(label, True, True, 0)

        btn_connect = Gtk.Button(label="Connect")
        btn_connect.get_style_context().add_class("suggested-action")
        btn_connect.connect("clicked", lambda _b, p=name: self._on_connect_btn(p))
        box.pack_start(btn_connect, False, False, 0)

        btn_disconnect = Gtk.Button(label="Disconnect")
        btn_disconnect.get_style_context().add_class("destructive-action")
        btn_disconnect.connect("clicked", lambda _b, p=name: self._on_disconnect_btn(p))
        box.pack_start(btn_disconnect, False, False, 0)

        setattr(row, "_btn_connect", btn_connect)
        setattr(row, "_btn_disconnect", btn_disconnect)

        row.add(box)
        self._listbox.add(row)
        row.show_all()
        
        self._refresh_row_buttons()

    def _refresh_row_buttons(self):
        # Update sensitivity of all buttons based on current state
        for row in self._listbox.get_children():
            name = getattr(row, ROW_NAME_ATTR, None)
            btn_c = getattr(row, "_btn_connect", None)
            btn_d = getattr(row, "_btn_disconnect", None)
            
            if not btn_c or not btn_d:
                continue
                
            if self._current_state == "disconnected":
                btn_c.set_sensitive(True)
                btn_d.set_sensitive(False)
            elif self._current_state in ("connecting", "disconnecting"):
                btn_c.set_sensitive(False)
                btn_d.set_sensitive(False)
            elif self._current_state == "connected":
                if name == self._active_profile:
                    btn_c.set_sensitive(False)
                    btn_d.set_sensitive(True)
                else:
                    # Another profile is connected, so we can connect to this one (switching)
                    btn_c.set_sensitive(True)
                    btn_d.set_sensitive(False)
            elif self._current_state == "error":
                btn_c.set_sensitive(True)
                btn_d.set_sensitive(False)

    def _on_load_clicked(self) -> None:
        if self._on_load_cb:
            self._on_load_cb()

    def _on_connect_btn(self, name: str) -> None:
        if self._on_connect_cb:
            self._on_connect_cb(name)

    def _on_disconnect_btn(self, name: str) -> None:
        if self._on_disconnect_cb:
            self._on_disconnect_cb(name)
