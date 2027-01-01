# enabling unstable mode
default persistent._mas_unstable_mode = False
default persistent._mas_can_update = True

# flag used so we know we just updated through the internal updater
default persistent._mas_just_updated = False

# legacy. These will be redirected to the s3 links after 090
#define mas_updater.regular = "http://updates.monikaafterstory.com/updates.json"
#define mas_updater.unstable = "http://unstable.monikaafterstory.com/updates.json"

# new s3 links
define mas_updater.regular = "http://d2vycydjjutzqv.cloudfront.net/updates.json"
define mas_updater.unstable = "http://dzfsgufpiee38.cloudfront.net/updates.json"

define mas_updater.force = False
define mas_updater.timeout = 10 # timeout default
define mas_updater._forced_updater_start_state = None

# transform for the sliding updater
transform mas_updater_slide:
    xpos 641 xanchor 0 ypos -35 yanchor 0
    linear 1.0 ypos 0 yanchor 0
    time 10.0
    linear 1.0 ypos -35 yanchor 0

image mas_update_available = ConditionSwitch(
    "not mas_globals.dark_mode",
    "mod_assets/updateavailable.png",
    "mas_globals.dark_mode",
    "mod_assets/updateavailable_d.png"
)

init -1 python:

    # custom displayable for the updater screen
    class MASUpdaterDisplayable(renpy.Displayable):
        # Handles checking for updates and downloading the release .zip
        # into updates_pendientes/ without extracting or overwriting game files.

        import pygame # mouse stuff
        import time # for timeouts
        import threading

        # CONSTANTS
        BUTTON_WIDTH = 120
        BUTTON_HEIGHT = 35
        BUTTON_BOT_SPACE = 50
        BUTTON_SPACING = 10

        FRAME_WIDTH = 560
        FRAME_HEIGHT = 250

        VIEW_WIDTH = 1280
        VIEW_HEIGHT = 720

        TEXT_YOFFSET = -15

        MOUSE_EVENTS = (
            pygame.MOUSEMOTION,
            pygame.MOUSEBUTTONUP,
            pygame.MOUSEBUTTONDOWN
        )

        TIMEOUT = 10 # 10 seconds

        # RETURN VALUES
        RET_VAL_RETRY_CANCEL = -4
        RET_VAL_MOVE_FOLDER = -3
        RET_VAL_CANCEL = -2
        RET_VAL_OK = -1
        RET_VAL_UPDATE = 1
        RET_VAL_ALREADY_DOWNLOADED = 2

        # STATES

        # prior to checking for an update. This is visually the same as
        # checking for an update.
        STATE_PRECHECK = -1

        # checking for an update. This should also be the initial state
        # update button disabled, cancel button clickable
        STATE_CHECKING = 0

        # update found (not yet downloaded)
        # download and cancel enabled
        STATE_BEHIND = 1

        # no update found
        # we are at the current version
        # update and cancel hidden, ok button is shown and enabled
        STATE_UPDATED = 2

        # timeout
        # we timed out.
        # Retry button enabled, cancel button enabled
        STATE_TIMEOUT = 3

        # incorrect response from server
        # didnt get an OK
        # Retry button enabled, cancel button enabled
        STATE_NO_OK = 4

        # json decoding error
        # didnt get a valid json from server
        # Retry button enabled, cancel button enabled
        STATE_BAD_JSON = 5

        # update already downloaded in updates_pendientes/
        STATE_ALREADY_DOWNLOADED = 6

        # downloading update .zip to updates_pendientes/
        STATE_DOWNLOADING = 7

        # error downloading update .zip
        STATE_DOWNLOAD_ERROR = 8


        def __init__(self, update_link, start_state=None):
            """
            Constructor
            """
            super(renpy.Displayable, self).__init__()

            self.update_link = update_link
            self.latest_version = ""
            self.downloaded_filename = ""
            self.downloaded_filepath = ""
            self._mod_info = None
            self._download_error = ""

            # background tile
            # hangman frame color (50% trans)
            self.background = Solid(
                "#FFE6F47F",
                xsize=self.VIEW_WIDTH,
                ysize=self.VIEW_HEIGHT
            )

            # confirm screen (black, 70%)
            self.confirm = Solid(
                "#000000B2",
                xsize=self.FRAME_WIDTH,
                ysize=self.FRAME_HEIGHT
            )

            # calculate positions
            # top left x, y
            self._confirm_x = int((self.VIEW_WIDTH - self.FRAME_WIDTH) / 2)
            self._confirm_y = int((self.VIEW_HEIGHT - self.FRAME_HEIGHT) / 2)

            # top left, center button x y
            button_center_x = (
                int((self.FRAME_WIDTH - self.BUTTON_WIDTH) / 2) +
                self._confirm_x
            )
            button_center_y = (
                (self._confirm_y + self.FRAME_HEIGHT) -
                self.BUTTON_BOT_SPACE
            )

            # top left, left button x y
            button_left_x = (
                int(
                    (
                        self.FRAME_WIDTH -
                        (
                            (2 * self.BUTTON_WIDTH) +
                            self.BUTTON_SPACING
                        )
                    ) / 2
                ) +
                self._confirm_x
            )
            button_left_y = button_center_y

            # create the buttons
            self._button_ok = MASButtonDisplayable.create_stb(
                _("Ok"),
                False,
                button_center_x,
                button_center_y,
                self.BUTTON_WIDTH,
                self.BUTTON_HEIGHT,
                hover_sound=gui.hover_sound,
                activate_sound=gui.activate_sound
            )

            self._button_cancel = MASButtonDisplayable.create_stb(
                _("Cancel"),
                False,
                button_left_x + self.BUTTON_WIDTH + self.BUTTON_SPACING,
                button_left_y,
                self.BUTTON_WIDTH,
                self.BUTTON_HEIGHT,
                hover_sound=gui.hover_sound,
                activate_sound=gui.activate_sound
            )

            self._button_cancel_center = MASButtonDisplayable.create_stb(
                _("Cancel"),
                False,
                button_center_x,
                button_center_y,
                self.BUTTON_WIDTH,
                self.BUTTON_HEIGHT,
                hover_sound=gui.hover_sound,
                activate_sound=gui.activate_sound
            )

            self._button_update = MASButtonDisplayable.create_stb(
                _("Download"),
                True,
                button_left_x,
                button_left_y,
                self.BUTTON_WIDTH,
                self.BUTTON_HEIGHT,
                hover_sound=gui.hover_sound,
                activate_sound=gui.activate_sound
            )

            self._button_retry = MASButtonDisplayable.create_stb(
                _("Retry"),
                True,
                button_left_x,
                button_left_y,
                self.BUTTON_WIDTH,
                self.BUTTON_HEIGHT,
                hover_sound=gui.hover_sound,
                activate_sound=gui.activate_sound
            )

            # confirm text
            self._text_checking = Text(
                _("Checking for updates..."),
                font=gui.default_font,
                size=gui.text_size,
                color="#ffe6f4",
                outlines=[]
            )
            self._text_update = Text(
                _("New update available!"),
                font=gui.default_font,
                size=gui.text_size,
                color="#ffe6f4",
                outlines=[]
            )
            self._text_noupdate = Text(
                _("No update found."),
                font=gui.default_font,
                size=gui.text_size,
                color="#ffe6f4",
                outlines=[]
            )
            self._text_timeout = Text(
                _("Connection timed out."),
                font=gui.default_font,
                size=gui.text_size,
                color="#ffe6f4",
                outlines=[]
            )
            self._text_badresponse = Text(
                _("Server returned bad response."),
                font=gui.default_font,
                size=gui.text_size,
                color="#ffe6f4",
                outlines=[]
            )
            self._text_badjson = Text(
                _("Server returned bad JSON."),
                font=gui.default_font,
                size=gui.text_size,
                color="#ffe6f4",
                outlines=[]
            )
            self._text_downloading = Text(
                _("Downloading update package..."),
                font=gui.default_font,
                size=gui.text_size,
                color="#ffe6f4",
                outlines=[],
                text_align=0.5
            )
            self._text_already_downloaded = Text(
                _("Update already downloaded!"),
                font=gui.default_font,
                size=gui.text_size,
                color="#ffe6f4",
                outlines=[],
                text_align=0.5
            )
            self._text_download_error = Text(
                _("Failed to download update."),
                font=gui.default_font,
                size=gui.text_size,
                color="#ffe6f4",
                outlines=[],
                text_align=0.5
            )

            # grouped buttons
            self._checking_buttons = [
                self._button_update,
                self._button_cancel,
            ]
            self._behind_buttons = self._checking_buttons
            self._updated_buttons = [self._button_ok]
            self._downloading_buttons = [self._button_cancel_center]
            self._timeout_buttons = [
                self._button_retry,
                self._button_cancel,
            ]

            # initial state
            if not config.developer or start_state is None:
                start_state = self.STATE_PRECHECK
            self._state = start_state

            # initial button states
            self._button_update.disable()

            # initial time
            self._prev_time = time.time()

            # retry clicked?
            self._retry_clicked = False

            # thread stuff
            self._check_thread = None
            self._thread_result = list()
            self._check_info = dict()

            # download thread stuff
            self._download_thread = None
            self._download_result = list()
            self._download_cancel = threading.Event()
            self._download_progress = [0, 0]


        def _make_text(self, msg):
            return Text(
                msg,
                font=gui.default_font,
                size=gui.text_size,
                color="#ffe6f4",
                outlines=[],
                text_align=0.5
            )


        def _startDownload(self):
            """
            Launches the background thread to download the update .zip into
            updates_pendientes/ without extracting it.
            """
            self._download_result = list()
            self._download_cancel = threading.Event()
            self._download_progress = [0, 0]
            self._download_error = ""
            self._state = self.STATE_DOWNLOADING

            def _progress_cb(downloaded, total):
                self._download_progress[0] = downloaded
                self._download_progress[1] = total

            def _worker():
                res = store.mas_updater.downloadUpdateZip(
                    self.latest_version,
                    mod_info=self._mod_info,
                    progress_cb=_progress_cb,
                    cancel_event=self._download_cancel
                )
                self._download_result.append(res)

            self._download_thread = threading.Thread(target=_worker)
            self._download_thread.daemon = True
            self._download_thread.start()


        def _checkUpdate(self):
            """
            Does the purely logical update checking and download monitoring.
            """

            if self._state == self.STATE_CHECKING:
                # checking for updates

                # lists are thread-safe!
                if len(self._thread_result) > 0:
                    self._state = self._thread_result.pop()

                    # special state processing
                    if self._state == self.STATE_BEHIND:
                        self.latest_version = self._check_info.get("version", "")
                        self._mod_info = self._check_info.get("mod_info", None)

                        already, fname, fpath = store.mas_updater.isVersionAlreadyDownloaded(
                            self.latest_version,
                            self._mod_info
                        )
                        self.downloaded_filename = fname
                        self.downloaded_filepath = fpath

                        if already:
                            self._text_already_downloaded = self._make_text(
                                _("Update v{0} is already downloaded\nin updates_pendientes/.").format(
                                    self.latest_version
                                )
                            )
                            self._state = self.STATE_ALREADY_DOWNLOADED
                        else:
                            self._text_update = self._make_text(
                                _("New update available: v{0}\nDownload .zip to updates_pendientes/?").format(
                                    self.latest_version
                                )
                            )
                            self._button_update.enable()

                elif time.time() - self._prev_time > self.TIMEOUT:
                    # timeout!
                    self._state = self.STATE_TIMEOUT

            elif self._state == self.STATE_PRECHECK:
                # pre check, launch the checking thread
                self._thread_result = list()
                self._check_info = dict()
                self._check_thread = threading.Thread(
                    target=MASUpdaterDisplayable._sendRequest,
                    args=(self.update_link, self._thread_result, self._check_info)
                )
                self._check_thread.daemon = True
                self._check_thread.start()
                self._state = self.STATE_CHECKING

            elif self._state == self.STATE_DOWNLOADING:
                if len(self._download_result) > 0:
                    status, fname, fpath, err_msg = self._download_result.pop()
                    self.downloaded_filename = fname or self.downloaded_filename
                    self.downloaded_filepath = fpath or self.downloaded_filepath

                    if status == "downloaded":
                        renpy.end_interaction(self.RET_VAL_UPDATE)
                    elif status == "already_exists":
                        renpy.end_interaction(self.RET_VAL_ALREADY_DOWNLOADED)
                    elif status == "cancelled":
                        renpy.end_interaction(self.cancel_value())
                    else:
                        self._download_error = err_msg or _("Download failed.")
                        self._text_download_error = self._make_text(
                            _("Failed to download v{0}.").format(self.latest_version)
                        )
                        self._state = self.STATE_DOWNLOAD_ERROR


        @staticmethod
        def _handleRedirect(new_url):
            """
            Attempts to connect to the redirected url
            IN:
                new_url - the redirect we want to connect to
            Returns read_json if we got a connection, None otherwise
            """
            import urllib.request

            try:
                req = urllib.request.Request(
                    new_url,
                    headers={"User-Agent": "MonikaAfterStory-Py3-Updater"}
                )
                with urllib.request.urlopen(req, timeout=MASUpdaterDisplayable.TIMEOUT) as resp:
                    if getattr(resp, "status", 200) != 200:
                        return None
                    return resp.read().decode("utf-8", errors="replace")

            except Exception:
                return None

        def cancel_value(self):
            """
            Returns appropriate cancel value that should be returned upon
            a cancel click.

            RETURNS: an appropriate RET_VAL_*_CANCEL value.
            """
            if self._retry_clicked:
                return self.RET_VAL_RETRY_CANCEL
            return self.RET_VAL_CANCEL

        @staticmethod
        def _sendRequest(update_link, thread_result, info_out=None):
            """
            Sends out the http request and checks latest version info.
            NOTE: designed to be called as a background thread
            ASSUMES:
                thread_result
                    appends appropriate state for use
                info_out (optional dict)
                    populated with "version" and "mod_info" when available
            """
            import urllib.request
            import urllib.error
            import json

            read_json = None

            try:
                req = urllib.request.Request(
                    update_link,
                    headers={"User-Agent": "MonikaAfterStory-Py3-Updater"}
                )
                with urllib.request.urlopen(req, timeout=MASUpdaterDisplayable.TIMEOUT) as resp:
                    status = getattr(resp, "status", 200)
                    if status != 200:
                        thread_result.append(MASUpdaterDisplayable.STATE_NO_OK)
                        return
                    read_json = resp.read().decode("utf-8", errors="replace")

            except urllib.error.HTTPError:
                thread_result.append(MASUpdaterDisplayable.STATE_NO_OK)
                return

            except Exception:
                # timeout / connection error
                thread_result.append(MASUpdaterDisplayable.STATE_TIMEOUT)
                return

            # now to parse the json
            try:
                read_json = json.loads(read_json)

            except ValueError:
                # error decoding the json
                thread_result.append(MASUpdaterDisplayable.STATE_BAD_JSON)
                return

            # now to get the pretty version
            try:
                _mod = read_json.get("Mod", None)

            except Exception:
                # this wasnt a dict?!
                thread_result.append(MASUpdaterDisplayable.STATE_BAD_JSON)
                return

            if _mod is None:
                # json is missing Mod
                thread_result.append(MASUpdaterDisplayable.STATE_BAD_JSON)
                return

            latest_version = _mod.get("pretty_version", None)

            if latest_version is None:
                # json is missing pretty version
                thread_result.append(MASUpdaterDisplayable.STATE_BAD_JSON)
                return

            if info_out is not None:
                info_out["version"] = latest_version
                info_out["mod_info"] = _mod

            # old version check
            if persistent._mas_unstable_mode:
                # rpartition the ., the last item should be build number
                lv_build_number = store.mas_utils.tryparseint(
                    latest_version.rpartition(".")[2],
                    default=None
                )
                build_number = store.mas_utils.tryparseint(
                    config.version.rpartition(".")[2],
                    default=None
                )
                if lv_build_number is None or build_number is None:
                    thread_result.append(MASUpdaterDisplayable.STATE_BAD_JSON)
                    return

                lv_is_old = lv_build_number <= build_number

            else:
                # just replace dots with underscores, prefix v
                parsed_version = "v" + latest_version.replace(".", "_")
                lv_is_old = parsed_version in store.updates.version_updates

            # okay we have a latest version, compare to the current version
            if latest_version == config.version or lv_is_old:
                # same version (or version on server is older)
                thread_result.append(MASUpdaterDisplayable.STATE_UPDATED)

            else:
                # new version found!
                thread_result.append(MASUpdaterDisplayable.STATE_BEHIND)

            return


        def render(self, width, height, st, at):
            """
            RENDER
            """

            # check states
            self._checkUpdate()

            # now render
            r = renpy.Render(width, height)

            # starting with backgrounds
            back = renpy.render(self.background, width, height, st, at)
            confirm = renpy.render(self.confirm, width, height, st, at)

            redraw_delay = 1.0

            if (
                    self._state == self.STATE_CHECKING
                    or self._state == self.STATE_PRECHECK
                ):
                # checking for updates
                display_text = renpy.render(
                    self._text_checking,
                    width,
                    height,
                    st,
                    at
                )
                display_buttons = self._checking_buttons

            elif self._state == self.STATE_UPDATED:
                # no update available
                display_text = renpy.render(
                    self._text_noupdate,
                    width,
                    height,
                    st,
                    at
                )
                display_buttons = self._updated_buttons

            elif self._state == self.STATE_ALREADY_DOWNLOADED:
                # update already downloaded in updates_pendientes/
                display_text = renpy.render(
                    self._text_already_downloaded,
                    width,
                    height,
                    st,
                    at
                )
                display_buttons = self._updated_buttons

            elif self._state == self.STATE_BEHIND:
                # update available
                display_text = renpy.render(
                    self._text_update,
                    width,
                    height,
                    st,
                    at
                )
                display_buttons = self._behind_buttons

            elif self._state == self.STATE_DOWNLOADING:
                # downloading update .zip
                dl_bytes, total_bytes = self._download_progress
                dl_mb = dl_bytes / (1024.0 * 1024.0)
                if total_bytes > 0:
                    tot_mb = total_bytes / (1024.0 * 1024.0)
                    pct = int(min(100, (dl_bytes * 100) // total_bytes))
                    prog_msg = _("Downloading v{0}...\n{1}% ({2:.1f} / {3:.1f} MB)").format(
                        self.latest_version, pct, dl_mb, tot_mb
                    )
                else:
                    prog_msg = _("Downloading v{0}...\n{1:.1f} MB").format(
                        self.latest_version, dl_mb
                    )
                self._text_downloading = self._make_text(prog_msg)
                display_text = renpy.render(
                    self._text_downloading,
                    width,
                    height,
                    st,
                    at
                )
                display_buttons = self._downloading_buttons
                redraw_delay = 0.25

            else:
                # timed out / connection error / json error / download error

                if self._state == self.STATE_TIMEOUT:
                    display_text = renpy.render(
                        self._text_timeout,
                        width,
                        height,
                        st,
                        at
                    )

                elif self._state == self.STATE_NO_OK:
                    display_text = renpy.render(
                        self._text_badresponse,
                        width,
                        height,
                        st,
                        at
                    )

                elif self._state == self.STATE_DOWNLOAD_ERROR:
                    display_text = renpy.render(
                        self._text_download_error,
                        width,
                        height,
                        st,
                        at
                    )

                else:
                    display_text = renpy.render(
                        self._text_badjson,
                        width,
                        height,
                        st,
                        at
                    )

                display_buttons = self._timeout_buttons

            # render the buttons
            rendered_buttons = [
                (
                    x.render(width, height, st, at),
                    (x.xpos, x.ypos)
                )
                for x in display_buttons
            ]

            # get display text blit coords
            pw, ph = display_text.get_size()

            # now blit em all
            r.blit(back, (0, 0))
            r.blit(confirm, (self._confirm_x, self._confirm_y))
            r.blit(
                display_text,
                (
                    int((width - pw) / 2),
                    int((height - ph) / 2) + self.TEXT_YOFFSET
                )
            )
            for vis_b, xy in rendered_buttons:
                r.blit(vis_b, xy)

            # force a redraw so we keep checking updater
            renpy.redraw(self, redraw_delay)

            return r


        def event(self, ev, x, y, st):
            """
            EVENT
            """
            if ev.type in self.MOUSE_EVENTS:

                if (
                        self._state == self.STATE_CHECKING
                        or self._state == self.STATE_PRECHECK
                    ):
                    # checking for an update state

                    if self._button_cancel.event(ev, x, y, st):
                        return self.cancel_value()

                elif self._state == self.STATE_UPDATED:
                    # no update found

                    if self._button_ok.event(ev, x, y, st):
                        return self.RET_VAL_OK

                elif self._state == self.STATE_ALREADY_DOWNLOADED:
                    # update already exists in updates_pendientes/

                    if self._button_ok.event(ev, x, y, st):
                        return self.RET_VAL_ALREADY_DOWNLOADED

                elif self._state == self.STATE_BEHIND:
                    # found an update

                    if self._button_update.event(ev, x, y, st):
                        self._startDownload()
                        renpy.redraw(self, 0)
                        raise renpy.IgnoreEvent()

                    if self._button_cancel.event(ev, x, y, st):
                        return self.cancel_value()

                elif self._state == self.STATE_DOWNLOADING:
                    # currently downloading .zip

                    if self._button_cancel_center.event(ev, x, y, st):
                        self._download_cancel.set()
                        return self.cancel_value()

                else:
                    # timeout / connection / bad json / download error state

                    if self._button_cancel.event(ev, x, y, st):
                        return self.RET_VAL_RETRY_CANCEL

                    if self._button_retry.event(ev, x, y, st):
                        self._retry_clicked = True
                        if self._state == self.STATE_DOWNLOAD_ERROR and self.latest_version:
                            self._startDownload()
                        else:
                            self._button_update.disable()
                            self._prev_time = time.time()
                            self._state = self.STATE_PRECHECK

                renpy.redraw(self, 0)

            raise renpy.IgnoreEvent()


init python in mas_updater:

    PENDING_DIR_NAME = "updates_pendientes"
    GITHUB_REPO = "Monika-After-Story/MonikaModDev"
    USER_AGENT = "MonikaAfterStory-Py3-Updater"


    def getPendingUpdatesDir():
        """
        Returns the absolute path to <basedir>/updates_pendientes.
        """
        import os
        return os.path.join(renpy.config.basedir, PENDING_DIR_NAME)


    def getExpectedZipFilename(version_str, mod_info=None):
        """
        Determines the target .zip filename for a given version.
        """
        import os

        if isinstance(mod_info, dict):
            zip_url = mod_info.get("zip_url")
            if isinstance(zip_url, str) and zip_url.strip():
                base = os.path.basename(zip_url.split("?")[0].rstrip("/"))
                if base.endswith(".zip"):
                    return base

            zsync_url = mod_info.get("zsync_url")
            if isinstance(zsync_url, str) and zsync_url.endswith(".zsync"):
                base = os.path.basename(zsync_url[:-6] + ".zip")
                if base.endswith(".zip"):
                    return base

        return "Monika_After_Story-{0}-Mod.zip".format(version_str)


    def _isValidZipFile(filepath):
        """
        Returns True if filepath exists, is non-empty, and is a valid zip archive.
        """
        import os
        import zipfile

        try:
            if not os.path.isfile(filepath) or os.path.getsize(filepath) <= 0:
                return False
            return zipfile.is_zipfile(filepath)
        except Exception:
            return False


    def isVersionAlreadyDownloaded(version_str, mod_info=None):
        """
        Checks whether the update .zip for version_str is already present
        in updates_pendientes/.

        RETURNS:
            tuple (already_exists, filename, full_path)
        """
        import os

        pending_dir = getPendingUpdatesDir()
        expected_name = getExpectedZipFilename(version_str, mod_info)
        expected_path = os.path.join(pending_dir, expected_name)

        if _isValidZipFile(expected_path):
            return True, expected_name, expected_path

        # Also check any other valid .zip in updates_pendientes/ matching this version
        if version_str and os.path.isdir(pending_dir):
            try:
                for entry in sorted(os.listdir(pending_dir)):
                    if entry.endswith(".zip") and version_str in entry:
                        cand_path = os.path.join(pending_dir, entry)
                        if _isValidZipFile(cand_path):
                            return True, entry, cand_path
            except Exception:
                pass

        return False, expected_name, expected_path


    def resolveZipDownloadCandidates(version_str, mod_info=None):
        """
        Builds an ordered list of (url, filename) candidates to download the
        release .zip for version_str without extracting anything.
        """
        import os
        import json
        import urllib.request

        candidates = []
        seen_urls = set()
        expected_name = getExpectedZipFilename(version_str, mod_info)

        def _add(url, fname):
            if url and url not in seen_urls:
                seen_urls.add(url)
                candidates.append((url, fname))

        # 1. Explicit zip_url in updates.json if provided
        if isinstance(mod_info, dict):
            zip_url = mod_info.get("zip_url")
            if isinstance(zip_url, str) and zip_url.startswith(("http://", "https://")):
                _add(zip_url, expected_name)

        # 2. Direct GitHub Releases asset URL for this version
        if version_str:
            _add(
                "https://github.com/{0}/releases/download/v{1}/{2}".format(
                    GITHUB_REPO, version_str, expected_name
                ),
                expected_name
            )

        # 3. GitHub Releases API lookup (handles alternate zip asset names)
        if version_str:
            api_url = "https://api.github.com/repos/{0}/releases/tags/v{1}".format(
                GITHUB_REPO, version_str
            )
            try:
                req = urllib.request.Request(
                    api_url,
                    headers={
                        "User-Agent": USER_AGENT,
                        "Accept": "application/vnd.github+json"
                    }
                )
                with urllib.request.urlopen(req, timeout=15) as resp:
                    if getattr(resp, "status", 200) == 200:
                        rel_data = json.loads(resp.read().decode("utf-8", errors="replace"))
                        assets = rel_data.get("assets", [])
                        mod_zips = []
                        other_zips = []
                        for asset in assets:
                            a_name = asset.get("name", "")
                            a_url = asset.get("browser_download_url", "")
                            if a_name.endswith(".zip") and a_url:
                                if "Mod.zip" in a_name:
                                    mod_zips.append((a_url, a_name))
                                else:
                                    other_zips.append((a_url, a_name))
                        for a_url, a_name in mod_zips + other_zips:
                            _add(a_url, a_name)
                        zipball = rel_data.get("zipball_url")
                        if zipball:
                            _add(zipball, "Monika_After_Story-{0}-source.zip".format(version_str))
            except Exception:
                pass

        # 4. Final fallback: GitHub source tag zip
        if version_str:
            _add(
                "https://github.com/{0}/archive/refs/tags/v{1}.zip".format(
                    GITHUB_REPO, version_str
                ),
                "Monika_After_Story-{0}-source.zip".format(version_str)
            )

        return candidates


    def downloadUpdateZip(version_str, mod_info=None, progress_cb=None, cancel_event=None):
        """
        Downloads ONLY the compressed .zip for version_str into
        <basedir>/updates_pendientes/ without extracting or modifying any game
        files.

        RETURNS:
            tuple (status, filename, full_path, error_message)
            status is one of: "already_exists", "downloaded", "cancelled", "error"
        """
        import os
        import urllib.request

        pending_dir = getPendingUpdatesDir()
        os.makedirs(pending_dir, exist_ok=True)

        already, existing_name, existing_path = isVersionAlreadyDownloaded(version_str, mod_info)
        if already:
            return "already_exists", existing_name, existing_path, None

        candidates = resolveZipDownloadCandidates(version_str, mod_info)
        last_err = "No valid download URL found."
        chunk_size = 65536

        for url, fname in candidates:
            dest_path = os.path.join(pending_dir, fname)
            tmp_path = dest_path + ".part"

            if _isValidZipFile(dest_path):
                return "already_exists", fname, dest_path, None

            try:
                req = urllib.request.Request(
                    url,
                    headers={"User-Agent": USER_AGENT}
                )
                with urllib.request.urlopen(req, timeout=30) as resp:
                    status_code = getattr(resp, "status", 200)
                    if status_code != 200:
                        last_err = "HTTP {0}".format(status_code)
                        continue

                    total_hdr = resp.headers.get("Content-Length")
                    total_bytes = int(total_hdr) if (total_hdr and total_hdr.isdigit()) else 0
                    downloaded = 0

                    with open(tmp_path, "wb") as out_f:
                        while True:
                            if cancel_event is not None and cancel_event.is_set():
                                break
                            chunk = resp.read(chunk_size)
                            if not chunk:
                                break
                            out_f.write(chunk)
                            downloaded += len(chunk)
                            if progress_cb is not None:
                                progress_cb(downloaded, total_bytes)

                if cancel_event is not None and cancel_event.is_set():
                    try:
                        if os.path.isfile(tmp_path):
                            os.remove(tmp_path)
                    except Exception:
                        pass
                    return "cancelled", fname, dest_path, None

                if not _isValidZipFile(tmp_path):
                    last_err = "Downloaded file is not a valid ZIP archive."
                    try:
                        if os.path.isfile(tmp_path):
                            os.remove(tmp_path)
                    except Exception:
                        pass
                    continue

                os.replace(tmp_path, dest_path)
                return "downloaded", fname, dest_path, None

            except Exception as e:
                last_err = str(e)
                try:
                    if os.path.isfile(tmp_path):
                        os.remove(tmp_path)
                except Exception:
                    pass

        return "error", existing_name, existing_path, last_err


    def checkUpdate():
        """
        RETURNS:
            update_link if we should check for updates
            None if cooldown has not elapsed yet
        """
        import time

        curr_time = time.time()

        if renpy.game.persistent._mas_unstable_mode:
            update_link = unstable
        else:
            update_link = regular

        last_updated = renpy.game.persistent._update_last_checked.get(update_link, 0)

        if last_updated > curr_time:
            last_updated = 0

        # Py3 safe updater downloads .zip to updates_pendientes/ and does not
        # depend on Ren'Py's built-in zsync/update folder installer.
        can_update = True
        renpy.game.persistent._mas_can_update = can_update

        if force:
            check_wait = 0
        else:
            # wait 24 hours before checking automatically
            check_wait = 3600 * 24

        if curr_time - last_updated > check_wait and can_update:
            return update_link

        return None


init 10 python:

    def _mas_backgroundUpdateCheck():
        """
        THIS IS A PRIVATE FUNCTION
        Background update check
        """
        import store.mas_updater as mas_updater

        update_link = mas_updater.checkUpdate()

        if not update_link:
            return

        # now we create the thread list for rendering
        thread_result = list()
        MASUpdaterDisplayable._sendRequest(update_link, thread_result)

        if len(thread_result) > 0:
            # the update returned a result
            state = thread_result.pop()

            if state == MASUpdaterDisplayable.STATE_BEHIND:
                # we have an update available
                renpy.show(
                    "mas_update_available",
                    at_list=[mas_updater_slide],
                    layer="front",
                    zorder=18,
                    tag="masupdateroverlay"
                )

        return


    def mas_backgroundUpdateCheck():
        """
        This launches the background update thread
        """
        import threading

        the_thread = threading.Thread(
            target=_mas_backgroundUpdateCheck
        )
        the_thread.daemon = True
        the_thread.start()

# Update cleanup flow:
init -894 python:

    def _mas_getBadFiles():
        """
        Searches through the entire mod_assets folder for any file
        with the '.new' extension and returns their paths
        RETURNS:
            a list containing the file names, list will be empty if
            there was no 'bad' files
        """
        import os

        return [
            os.path.join(root, file)
            for root, dirs, files in os.walk(os.path.join(config.gamedir, 'mod_assets'))
                for file in files
                    if file.endswith(".new")
        ]

    def mas_cleanBadUpdateFiles():
        """
        Moves any file with the '.new' extension to the correct file
        """
        import shutil
        files = _mas_getBadFiles()
        for file in files:
            shutil.move(file, file[:-4])

    # if we just updated
    if renpy.game.persistent._mas_just_updated:
        # check if we have files to move
        mas_cleanBadUpdateFiles()
        # reset the flag
        renpy.game.persistent._mas_just_updated = False


label mas_updater_steam_issue:
    show monika at t11
    m 1eub "[player]!{w=0.2} I see you're using Steam."
    m 1eksdlb "Unfortunately..."
    m 1efp "I can't run the updater because Steam is a meanie!"
    m 1eksdla "You'll have to manually install the update from the releases page on the mod's website.{w=0.2} {a=http://www.monikaafterstory.com/releases.html}Click here to go to releases page{/a}."
    m 1hua "Make sure to say goodbye to me first before installing the update."
    return

label mas_updater_rpy_issue:
    show monika at t11
    m 2eksdla "[player]...I see you have some rpy files in your game directory."
    if renpy.seen_label("monika_rpy_files"):
        m 2rksdlc "I'm sure you remember when I mentioned that those files can cause problems when you update..."
    else:
        m 2rksdlc "Those files can cause some problems when you update..."

    m 3rksdlb "So I can't run the updater while those are in there."
    m 1eua "I can delete those for you and run the updater if you want though!"

    m 1eua "Would you like me to delete them?{nw}"
    menu:
        m "Would you like me to delete them?{fast}"

        "Yes, please.":
            m 1hua "Sure!"

            #Delete files
            call mas_rpy_file_delete()

            m 3hub "There we go!"
            #Hide screen
            hide screen mas_py_console_teaching
            show monika at t11

            #Also going to rmallEVL here
            $ mas_rmallEVL("monika_rpy_files")

            m 2dsc "Now let me just run the updater.{w=0.5}.{w=0.5}.{nw}"
            window hide

            #Run the updater
            jump update_now

        "No, thanks.":
            m 3eka "Alright [player]. If you delete them and then try to update again, I'll run the updater for you."

    return

label mas_updater_py3_downloaded(upd_version="", upd_filename=""):
    show monika at t11
    m 1eub "Good news, [player]!{w=0.2} There's a new update available: {b}v[upd_version]{/b}."
    m 3eua "I downloaded the package ({i}[upd_filename]{/i}) into the {i}updates_pendientes{/i} folder for you."
    m 1eka "Since we're running on Python 3, I didn't extract or install it over our game files so nothing gets overwritten."
    m 1hua "It's saved there and ready whenever you want to adapt and compile it for Python 3, [player]~"
    return

label mas_updater_py3_already_downloaded(upd_version="", upd_filename=""):
    show monika at t11
    m 1eua "Hey [player], it looks like {b}v[upd_version]{/b} is already waiting for you!"
    m 3eub "I found {i}[upd_filename]{/i} already saved inside the {i}updates_pendientes{/i} folder, so I didn't download it again."
    m 1hua "Nothing was extracted or overwritten—it's all ready whenever you want to adapt and compile it for Python 3~"
    return

label forced_update_now:
    $ mas_updater.force = True

    # Note: In the Python 3 / Ren'Py 8 build, the updater only downloads the
    # compressed .zip into updates_pendientes/ without extracting or modifying
    # game files, so .rpy files in game/ are kept intact.
    jump update_now

# This label handles checking for updates and safely downloading the .zip
# into <basedir>/updates_pendientes/ without restarting or overwriting files.
label update_now:
    # screen check
    if renpy.showing("masupdateroverlay", layer="front"):
        hide masupdateroverlay onlayer front
    if renpy.showing("masupdateroverlay", layer="overlay"):
        hide masupdateroverlay

    $ update_link = store.mas_updater.checkUpdate()

    if update_link:

        python hide:
            import time
            global updater_selection, updater_version, updater_filename
            _disp = MASUpdaterDisplayable(
                update_link,
                start_state=mas_updater._forced_updater_start_state
            )
            ui.add(_disp)
            updater_selection = ui.interact()
            updater_version = _disp.latest_version
            updater_filename = _disp.downloaded_filename
            persistent._update_last_checked[update_link] = time.time()

        $ mas_updater.force = False

        if updater_selection == MASUpdaterDisplayable.RET_VAL_UPDATE:
            $ mas_RaiseShield_core()
            call mas_updater_py3_downloaded(upd_version=updater_version, upd_filename=updater_filename)
            if store.mas_globals.dlg_workflow:
                $ enable_esc()
                $ mas_MUINDropShield()
            else:
                $ mas_DropShield_core()
            return updater_selection

        elif updater_selection == MASUpdaterDisplayable.RET_VAL_ALREADY_DOWNLOADED:
            $ mas_RaiseShield_core()
            call mas_updater_py3_already_downloaded(upd_version=updater_version, upd_filename=updater_filename)
            if store.mas_globals.dlg_workflow:
                $ enable_esc()
                $ mas_MUINDropShield()
            else:
                $ mas_DropShield_core()
            return updater_selection

        return updater_selection

    $ mas_updater.force = False
    return
