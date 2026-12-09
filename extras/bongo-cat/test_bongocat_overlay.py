from copy import deepcopy
import unittest

import bongocat_overlay as overlay


WS = [{"id": -1337, "name": "gaming", "monitor": "DP-1"}]
TARGET = {"id": 0, "name": "DP-1", "activeWorkspace": {"id": -1337, "name": "gaming"},
          "x": -1920, "y": 0, "width": 1920, "height": 1080, "scale": 1.0, "transform": 0}
CAT = {"class": "BongoCat.x86_64", "title": "BongoCat", "mapped": True, "xwayland": True,
       "address": "0xcafe", "monitor": 1, "workspace": {"id": 4, "name": "4"}, "size": [1920, 1080],
       "at": [0, 0], "pinned": True, "floating": True, "fullscreen": 0}


class OverlayTests(unittest.TestCase):
    def setUp(self):
        self.cat = deepcopy(CAT)
        self.calls = []

    def invoke(self, command, expr):
        self.assertEqual(command, "dispatch")
        self.assertIn('window="address:0xcafe"', expr)
        self.calls.append(expr)
        if 'action="unset"' in expr:
            self.cat["pinned"] = False
        elif 'action="set"' in expr:
            self.cat["pinned"] = True
        elif 'workspace="name:gaming",follow=false' in expr:
            self.cat["workspace"] = {"name": "gaming"}
            self.cat["monitor"] = 0
        elif 'x=-1920,y=0,relative=false' in expr:
            self.cat["at"] = [-1920, 0]
        else:
            self.fail(f"Orden inesperada: {expr}")
        return "ok"

    def run_apply(self, monitor=TARGET, workspaces=WS):
        return overlay.apply(
            deepcopy(self.cat), monitor, workspaces, lambda: deepcopy(self.cat),
            invoke=self.invoke, pause=lambda _: None
        )

    def test_selects_only_unique_verified_window(self):
        self.assertEqual(overlay.unique_cat([CAT, {**CAT, "class": "kitty"}]), CAT)
        for not_cat in (
            {**CAT, "class": "python"}, {**CAT, "xwayland": False},
            {**CAT, "title": "Configuración"}, {**CAT, "mapped": False},
            {**CAT, "hidden": True}, {**CAT, "address": '" bad'}
        ):
            with self.assertRaises(overlay.Error):
                overlay.unique_cat([not_cat])
        with self.assertRaises(overlay.Error):
            overlay.unique_cat([CAT, {**CAT, "class": "steam_app_3419430"}])

    def test_moves_and_repins_without_focus_or_resize(self):
        final = self.run_apply()
        self.assertEqual(len(self.calls), 4)
        self.assertEqual(final["at"], [-1920, 0])
        self.assertEqual(final["size"], [1920, 1080])
        self.assertTrue(final["pinned"])
        self.assertFalse(any("resize" in c or ".focus" in c for c in self.calls))
        self.run_apply()
        self.assertEqual(len(self.calls), 4)

    def test_mismatch_refuses_smaller_target(self):
        with self.assertRaises(overlay.Error):
            self.run_apply({**TARGET, "width": 1280})
        self.assertFalse(self.calls)

    def test_larger_target_keeps_original_size(self):
        final = self.run_apply({**TARGET, "width": 2560, "height": 1440})
        self.assertEqual(final["size"], [1920, 1080])

    def test_special_or_wrong_monitor_aborts_before_change(self):
        for target, workspaces in (
            ({**TARGET, "activeWorkspace": {"id": -99, "name": "special:chat"}}, []),
            (TARGET, [{**WS[0], "monitor": "HDMI-A-1"}]),
            ({**TARGET, "scale": 1.25}, WS),
        ):
            with self.assertRaises(overlay.Error):
                self.run_apply(target, workspaces)
        self.assertFalse(self.calls)

    def test_named_workspace_without_id_matches_hyprland_057(self):
        monitor = {**TARGET, "activeWorkspace": {"address": "gaming", "name": "gaming", "type": "normal"}}
        workspaces = [{"name": "gaming", "monitor": "DP-1"}]
        final = self.run_apply(monitor, workspaces)
        self.assertEqual(final["workspace"], {"name": "gaming"})
        self.assertTrue(final["pinned"])

    def test_address_changed_aborts_before_change(self):
        with self.assertRaises(overlay.Error):
            overlay.apply(CAT, TARGET, WS, lambda: {**CAT, "address": "0xdead"}, self.invoke)
        self.assertFalse(self.calls)

    def test_reply_must_confirm(self):
        with self.assertRaises(overlay.Error):
            overlay.dispatch("0xcafe", "pin", 'action="set"', lambda *_: "No such window")


if __name__ == "__main__":
    unittest.main()
