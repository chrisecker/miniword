"""
The cursor in math (a formula or another math element, also alone in
the text): its place (the innermost slot) framed; Alt+Up and Alt+Down
raise and lower (instead of moving the paragraph); Backspace at the
start and Delete at the end of a group or brackets ungroup it (remove
them); Space leaves an inner group (leave_group), in a text group it is a
space; Tab completes \\name, when it completes nothing, it lists the
matching commands (popup.py); Shift-Tab replaces \\name; Enter does
nothing.
"""

import wx
from ..texteditor.controller import ElementController
from ..texteditor.editor import Editor
from ..textmodel.texeltree import length
from ..layout.boxes import find_box_at
from ..textmodel.utils import get_path
from .formula import MathGroup, MATH, FormulaBox, RootBox, FractionBox, \
    ScriptBox, Fence, FenceBox, AccentBox, MatrixBox, DisplayBox, place_at, \
    FormulaPart, EncloseBox
from .commands import container_at, step_index, ungroup, leave_group, \
    complete, replace_command, completions, group_value
from .popup import CommandList
from ..mdelements.code import code_at

# the boxes of math elements in a row
ROW_BOXES = (FormulaBox, FormulaPart, RootBox, FractionBox, ScriptBox,
             FenceBox, AccentBox, EncloseBox, MatrixBox, DisplayBox)

STEPS = {'move_par_up': 1, 'move_par_down': -1}

# removed at their content's edge, the content stays
UNWRAPPED = (MathGroup, Fence)


class FormulaController(ElementController):
    auto_installable = True

    @classmethod
    def match(cls, editor, path):
        j = editor.index
        found = container_at(editor, MATH, j, j)
        if found is None:
            return None
        i, texel = found
        code = code_at(editor, j)
        if code is not None and code[0] > i:
            return None  # (in an expanded Raw in it: its controller)
        return cls(editor, texel, i, i + length(texel), len(path) - 1)

    def draw(self, painter):
        ElementController.draw(self, painter)
        editor = self.editor
        canvas = editor.canvas
        if canvas is None:
            return
        i = editor.index
        outer = [i1 for i1, i2, node in get_path(editor.target.texel, i)
                 if isinstance(node, MATH) and i1 < i < i2]
        if not outer:
            return
        found = find_box_at(canvas.layout, editor.abs_idx(outer[0]),
                            ROW_BOXES, editor.flow)
        if found and isinstance(found[2], FormulaPart):  # (broken: its part)
            found = find_box_at(canvas.layout, editor.abs_idx(i),
                                (FormulaPart,), editor.flow)
        if found is None:
            return
        j, (x, y), box = found
        place = place_at(box, editor.abs_idx(editor.index) - j, x, y)
        if place:
            x, y, slot = place
            slot.device.draw_rect(x - 1, y - 1, slot.width + 2,
                                  slot.height + slot.depth + 2, painter)

    def on_key(self, key, event):
        if event.GetKeyCode() not in (ord(' '), wx.WXK_TAB) \
                or event.ControlDown():
            return False  # (Ctrl+I is a Tab, too)
        if group_value(self.editor, 'kind') == 'text':
            return False  # (as in the text)
        if event.GetKeyCode() == ord(' '):
            leave_group(self.editor)
        elif event.ShiftDown():
            replace_command(self.editor)
        elif not complete(self.editor):
            self.show_completions()
        return True

    def show_completions(self):
        names = completions(self.editor)
        if names and self.editor.canvas is not None:
            CommandList(self.editor.canvas, names).popup()

    def handle_action(self, action, shift):
        if action == 'insert_newline':
            return True  # (no paragraph break in math)
        if action in ('del_left', 'delete') and self.at_group_edge(action):
            ungroup(self.editor, UNWRAPPED)
            return True
        if action not in STEPS:
            return ElementController.handle_action(self, action, shift)
        step_index(self.editor, STEPS[action])
        return True

    def at_group_edge(self, action):
        """Is the cursor (no selection) at the start (del_left) or the
        end (delete) of the innermost group's (brackets') content?"""
        editor = self.editor
        if editor.has_selection():
            return False
        j = editor.index
        found = container_at(editor, UNWRAPPED, j, j)
        if found is None:
            return False
        i, group = found
        if action == 'del_left':
            return j == i + 1
        return j == i + length(group) - 1


Editor.controller_registry.insert(0, FormulaController)  # innermost
