"""
The cursor in a formula: its place (the innermost slot) framed; Alt+Up
and Alt+Down raise and lower (instead of moving the paragraph).
"""

from ..texteditor.controller import ElementController
from ..texteditor.editor import Editor
from ..textmodel.texeltree import length
from ..layout.boxes import find_box_at
from .formula import Formula, FormulaBox, place_at
from .commands import container_at, step_index

STEPS = {'move_par_up': 1, 'move_par_down': -1}


class FormulaController(ElementController):
    auto_installable = True

    @classmethod
    def match(cls, editor, path):
        j = editor.index
        found = container_at(editor, Formula, j, j)
        if found is None:
            return None
        i, texel = found
        return cls(editor, texel, i, i + length(texel), len(path) - 1)

    def draw(self, painter):
        ElementController.draw(self, painter)
        editor = self.editor
        canvas = editor.canvas
        if canvas is None:
            return
        found = find_box_at(canvas.layout, editor.abs_idx(self.i1),
                            FormulaBox, editor.flow)
        if found is None:
            return
        j, (x, y), box = found
        place = place_at(box, editor.abs_idx(editor.index) - j, x, y)
        if place:
            x, y, slot = place
            slot.device.draw_rect(x - 1, y - 1, slot.width + 2,
                                  slot.height + slot.depth + 2, painter)

    def handle_action(self, action, shift):
        if action not in STEPS:
            return ElementController.handle_action(self, action, shift)
        step_index(self.editor, STEPS[action])
        return True


Editor.controller_registry.insert(0, FormulaController)  # innermost
