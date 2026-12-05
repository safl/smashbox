# SPDX-FileCopyrightText: Simon A. F. Lund <os@safl.dk>
#
# SPDX-License-Identifier: BSD-3-Clause

"""The game modes, played through Smashbox on SDL's offscreen video driver
and its software renderer, which need neither a display nor GL."""

import gc

import pygame
import pytest

import smashbox


def test_count_press():
    assert smashbox.count_press("12", "", "1") == "1"
    assert smashbox.count_press("12", "1", "2") == "12"
    assert smashbox.count_press("12", "", "2") is None
    assert smashbox.count_press("12", "1", "1") is None
    assert smashbox.count_press("7", "", "7") == "7"
    assert smashbox.count_press("7", "7", "7") is None


@pytest.mark.parametrize("end, rows", [(9, 1), (30, 3)])
def test_count_row_layout(end, rows):
    w, h = 1920, 1080
    cells = smashbox.count_row_layout(end, w, h)
    assert [n for n, _x, _y in cells] == list(range(1, end + 1))
    ys = sorted({y for _n, _x, y in cells})
    assert len(ys) == rows
    # Below the big target in the middle of the screen, above the edge.
    assert h * 0.7 < ys[0] and ys[-1] < h * 0.95
    assert all(w * 0.1 < x < w * 0.9 for _n, x, _y in cells)
    assert cells[-1][2] == ys[-1]  # the last number is on the bottom row


def test_every_game_has_a_colour_and_title():
    games = set(smashbox.Smashbox.GAME_STATES)
    assert set(smashbox.COUNT_TO) < games
    assert set(smashbox.Smashbox.MODE_COLORS) == games
    assert set(smashbox.PAPIRUS_TITLES) == games


@pytest.fixture
def app(monkeypatch):
    pygame.quit()  # the session may have initialised the dummy driver
    monkeypatch.setenv("SDL_VIDEODRIVER", "offscreen")
    # Smashbox asks for an accelerated renderer; the hint bypasses that.
    monkeypatch.setenv("SDL_RENDER_DRIVER", "software")
    monkeypatch.setenv("SDL_AUDIODRIVER", "dummy")
    monkeypatch.setenv("SMASHBOX_WINDOWED", "1")
    monkeypatch.setattr(smashbox, "papirus_hat_present", lambda: False)
    app = smashbox.Smashbox()
    yield app
    # pytest holds the app until after teardown; its Textures must go
    # before pygame.quit(), or freeing them later crashes.
    app.__dict__.clear()
    gc.collect()
    pygame.quit()


def type_keys(app, keys):
    for ch in keys:
        app._target_next_at = 0.0  # skip the pause after a hit
        app.handle_event(pygame.event.Event(
            pygame.KEYDOWN, key=ord(ch), unicode=ch, mod=0, scancode=0))


def play(app, game):
    while app.game_state != game:
        app.toggle_game_mode()


def test_counting_to_30(app):
    play(app, "counting-30")
    assert app.target[1] == "1"
    type_keys(app, "2")  # wrong key
    assert app._count_pos == 1
    type_keys(app, "".join(str(n) for n in range(1, 12)))
    assert app._count_pos == 12
    type_keys(app, "1")
    assert app._number_typed == "1" and app.target[1] == "12"
    app.draw()  # the half-typed number renders
    type_keys(app, "3")  # wrong second digit starts the number over
    assert app._number_typed == "" and app._count_pos == 12
    type_keys(app, "".join(str(n) for n in range(12, 31)))
    assert app._count_pos == 31 and app.target[1] == "0"
    app.draw()
    assert app._banner_text == "COUNTING  ·  30/30"
    type_keys(app, "0")
    assert app._count_pos == 1 and app.target[1] == "1"


def test_counting_to_9_is_unchanged(app):
    play(app, "counting")
    type_keys(app, "123456789")
    assert app._count_pos == 10 and app.target[1] == "0"
    app.draw()
    assert app._banner_text == "COUNTING  ·  9/9"
    type_keys(app, "0")
    assert app._count_pos == 1


def test_game_cycle(app):
    seen = [app.game_state]
    for _ in smashbox.Smashbox.GAME_STATES:
        app.toggle_game_mode()
        seen.append(app.game_state)
    assert seen == [*smashbox.Smashbox.GAME_STATES, "smash"]
