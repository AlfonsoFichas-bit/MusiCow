from __future__ import annotations

from pathlib import Path
from typing import Optional

from textual import on
from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, Vertical, VerticalScroll
from textual.reactive import reactive, var
from textual.widgets import (
    Button,
    Header,
    Footer,
    Input,
    Label,
    ListItem,
    ListView,
    ProgressBar,
    Static,
    TabbedContent,
    TabPane,
)


class NowPlayingWidget(Static):
    def __init__(self, **kwargs) -> None:
        super().__init__(**kwargs)
        self._title: str = ""
        self._channel: str = ""
        self._position: float = 0.0
        self._duration: float = 0.0

    def set_info(self, title: str, channel: str, duration: float = 0.0) -> None:
        self._title = title
        self._channel = channel
        self._duration = duration
        self.refresh()

    def set_position(self, pos: float) -> None:
        self._position = pos
        self.refresh()

    def render(self) -> str:
        if not self._title:
            return "[dim]No video loaded[/dim]"
        pos = format_time(self._position)
        dur = format_time(self._duration) if self._duration else "??:??"
        return (
            f"[bold cyan]{self._title}[/bold cyan]\n"
            f"[dim]{self._channel}[/dim]\n"
            f"[green]{pos}[/green] / [dim]{dur}[/dim]"
        )


def format_time(seconds: float) -> str:
    m, s = divmod(int(seconds), 60)
    h, m = divmod(m, 60)
    if h:
        return f"{h}:{m:02d}:{s:02d}"
    return f"{m:02d}:{s:02d}"


class YTPlayerApp(App):
    TITLE = "YT Player"
    SUB_TITLE = "YouTube TUI Player"
    CSS_PATH = "styles.tcss"
    BINDINGS = [
        Binding("q", "quit", "Quit"),
        Binding("space", "toggle_play", "Play/Pause"),
        Binding("n", "next_track", "Next"),
        Binding("p", "prev_track", "Previous"),
        Binding("up", "volume_up", "Vol Up"),
        Binding("down", "volume_down", "Vol Down"),
        Binding("s", "toggle_shuffle", "Shuffle"),
        Binding("r", "toggle_repeat", "Repeat"),
        Binding("f", "focus_search", "Search"),
    ]

    playlist: reactive[list[dict]] = reactive(list)
    current_index: reactive[int] = reactive(-1)
    is_playing: reactive[bool] = reactive(False)
    volume: reactive[int] = reactive(70)
    shuffle: reactive[bool] = reactive(False)
    repeat: reactive[bool] = reactive(False)
    position: reactive[float] = reactive(0.0)

    def compose(self) -> ComposeResult:
        yield Header()
        with TabbedContent(id="tabs"):
            with TabPane("Search", id="search-pane"):
                yield Input(placeholder="Search YouTube...", id="search-input")
                with Horizontal(id="search-actions"):
                    yield Button("Search", id="search-btn", variant="primary")
                yield Label("Results:", id="search-count")
                with VerticalScroll(id="search-scroll"):
                    yield ListView(id="search-list")

            with TabPane("Playlist", id="playlist-pane"):
                yield Label("Playlist (empty)", id="playlist-count")
                with VerticalScroll(id="playlist-scroll"):
                    yield ListView(id="playlist-list")
                with Horizontal(id="playlist-controls"):
                    yield Button("Clear", id="clear-btn", variant="error")
                    yield Button("Shuffle", id="shuffle-list-btn")

            with TabPane("Now Playing", id="nowplaying-pane"):
                yield NowPlayingWidget(id="now-playing-display")
                yield ProgressBar(id="progress-bar", total=100, show_eta=False)
                with Horizontal(id="player-controls"):
                    yield Button("<<", id="prev-btn")
                    yield Button("Play", id="play-btn", variant="primary")
                    yield Button(">>", id="next-btn")
                    yield Button("Stop", id="stop-btn", variant="error")
                with Horizontal(id="volume-row"):
                    yield Label("Volume:", id="vol-label")
                    yield Button("-", id="vol-down")
                    yield Button("+", id="vol-up")
                    yield Label("70%", id="vol-display")
                with Horizontal(id="mode-row"):
                    yield Button("Shuffle: OFF", id="shuffle-btn")
                    yield Button("Repeat: OFF", id="repeat-btn")
        yield Footer()

    def on_mount(self) -> None:
        self.query_one("#search-input", Input).focus()

    def action_toggle_play(self) -> None:
        self._toggle_play()

    def action_next_track(self) -> None:
        self._play_next()

    def action_prev_track(self) -> None:
        self._play_prev()

    def action_volume_up(self) -> None:
        self.volume = min(100, self.volume + 5)
        self._update_volume_display()

    def action_volume_down(self) -> None:
        self.volume = max(0, self.volume - 5)
        self._update_volume_display()

    def action_toggle_shuffle(self) -> None:
        self.shuffle = not self.shuffle
        self.query_one("#shuffle-btn").label = f"Shuffle: {'ON' if self.shuffle else 'OFF'}"

    def action_toggle_repeat(self) -> None:
        self.repeat = not self.repeat
        self.query_one("#repeat-btn").label = f"Repeat: {'ON' if self.repeat else 'OFF'}"

    def action_focus_search(self) -> None:
        tabs = self.query_one("#tabs", TabbedContent)
        tabs.active = "search-pane"
        self.query_one("#search-input", Input).focus()

    @on(Button.Pressed, "#search-btn")
    def handle_search(self) -> None:
        query = self.query_one("#search-input", Input).value.strip()
        if query:
            self.notify(f"Search for: {query}")

    @on(Input.Submitted, "#search-input")
    def handle_search_submit(self, event: Input.Submitted) -> None:
        if event.value.strip():
            self.notify(f"Search for: {event.value}")

    @on(Button.Pressed, "#clear-btn")
    def handle_clear(self) -> None:
        self.playlist.clear()
        self.current_index = -1
        self._update_playlist_display()

    @on(Button.Pressed, "#shuffle-list-btn")
    def handle_shuffle_list(self) -> None:
        import random
        random.shuffle(self.playlist)
        self._update_playlist_display()

    @on(Button.Pressed, "#play-btn")
    def handle_play(self) -> None:
        self._toggle_play()

    @on(Button.Pressed, "#stop-btn")
    def handle_stop(self) -> None:
        self.is_playing = False

    @on(Button.Pressed, "#prev-btn")
    def handle_prev(self) -> None:
        self._play_prev()

    @on(Button.Pressed, "#next-btn")
    def handle_next(self) -> None:
        self._play_next()

    @on(Button.Pressed, "#vol-up")
    def handle_vol_up(self) -> None:
        self.volume = min(100, self.volume + 5)
        self._update_volume_display()

    @on(Button.Pressed, "#vol-down")
    def handle_vol_down(self) -> None:
        self.volume = max(0, self.volume - 5)
        self._update_volume_display()

    @on(Button.Pressed, "#shuffle-btn")
    def handle_shuffle(self) -> None:
        self.shuffle = not self.shuffle
        self.query_one("#shuffle-btn").label = f"Shuffle: {'ON' if self.shuffle else 'OFF'}"

    @on(Button.Pressed, "#repeat-btn")
    def handle_repeat(self) -> None:
        self.repeat = not self.repeat
        self.query_one("#repeat-btn").label = f"Repeat: {'ON' if self.repeat else 'OFF'}"

    @on(ListView.Selected, "#search-list")
    def handle_search_select(self, event: ListView.Selected) -> None:
        idx = event.list_view.index
        self.notify(f"Selected result #{idx}")

    @on(ListView.Selected, "#playlist-list")
    def handle_playlist_select(self, event: ListView.Selected) -> None:
        idx = event.list_view.index
        if idx is not None and idx < len(self.playlist):
            self.current_index = idx
            self._play_current()

    def _toggle_play(self) -> None:
        self.is_playing = not self.is_playing
        if self.is_playing and self.current_index < 0 and self.playlist:
            self.current_index = 0
        self._play_current()

    def _play_current(self) -> None:
        if not self.playlist or self.current_index < 0:
            return
        item = self.playlist[self.current_index]
        display = self.query_one("#now-playing-display", NowPlayingWidget)
        display.set_info(
            title=item.get("title", "Unknown"),
            channel=item.get("channel", "Unknown"),
            duration=item.get("duration", 0),
        )
        self._highlight_playlist_item()
        tabs = self.query_one("#tabs", TabbedContent)
        tabs.active = "nowplaying-pane"

    def _play_next(self) -> None:
        if not self.playlist:
            return
        if self.shuffle:
            import random
            self.current_index = random.randint(0, len(self.playlist) - 1)
        else:
            self.current_index = (self.current_index + 1) % len(self.playlist)
        self._play_current()
        self.is_playing = True

    def _play_prev(self) -> None:
        if not self.playlist:
            return
        self.current_index = (self.current_index - 1) % len(self.playlist)
        self._play_current()
        self.is_playing = True

    def _highlight_playlist_item(self) -> None:
        try:
            list_view = self.query_one("#playlist-list", ListView)
            if 0 <= self.current_index < len(list_view.children):
                list_view.index = self.current_index
        except Exception:
            pass

    def _update_volume_display(self) -> None:
        self.query_one("#vol-display", Label).update(f"{self.volume}%")

    def _update_playlist_display(self) -> None:
        count = self.query_one("#playlist-count", Label)
        count.update(f"Playlist ({len(self.playlist)} tracks)")
        list_view = self.query_one("#playlist-list", ListView)
        list_view.clear()
        for i, item in enumerate(self.playlist):
            marker = " > " if i == self.current_index else "   "
            title = item.get("title", "Unknown")
            channel = item.get("channel", "")
            text = f"{marker}{title} — {channel}"
            list_view.append(ListItem(Label(text)))


if __name__ == "__main__":
    YTPlayerApp().run()
