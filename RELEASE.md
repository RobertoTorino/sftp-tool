# Releasing SFTP Tools

You never edit `VERSION` or `sftp_tools/__init__.py` by hand: `tools/release.py` sets both.

## Steps

1. **Commit your code changes** (everything except CHANGELOG):

   ```powershell
   git add sftp_tools tests
   git commit -m "What changed"
   ```

2. **Write the CHANGELOG entry** at the top of `CHANGELOG`. Its text becomes the release notes on GitHub.

   ```
   Changelog: 30-11-2026 14:00:00
   One line that says what this release does.
   - more detail, if needed

   ```

   The first line under `Changelog:` is also the commit message.

3. **Optional: build and test the exe locally** first: see [Local release (build)](#local-release-build).

4. **Run the release script**:

   ```powershell
   python tools/release.py patch      # 2.2.2 -> 2.2.3  (bug fixes)
   python tools/release.py minor      # 2.2.2 -> 2.3.0  (new features)
   python tools/release.py major      # 2.2.2 -> 3.0.0  (breaking changes)
   python tools/release.py 2.4.0      # an exact version
   ```

   It checks you are on `main`, nothing but CHANGELOG is uncommitted, and CHANGELOG has a new entry. Then it sets
   the version, runs the tests (and undoes the version change if they fail), commits, and tags `v<version>`.

5. **Push**: the script asks `Push main and v<version> now?`. Answer `y`.
   Or answer `n` (or use `--no-push`) and push later:

   ```powershell
   git push origin main
   git push origin v<version>
   ```

6. **Check the release**: pushing the tag starts the *Release* workflow on GitHub (Actions tab). It runs the
   tests, builds the exe and publishes `sftp-tools-<version>-windows.zip` with its `.sha256` under Releases.

## Local release (build)

Builds the same zip the GitHub workflow publishes, on your own PC, without tagging or pushing anything. Use it to
test the exe before a release, or to use a build without publishing it.

1. **Create the virtual environment and install the build tools** (once):

   ```powershell
   python -m venv .venv
   .\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt pyinstaller pillow
   ```

   `.venv/` is ignored by git. The build script and `tools/release.py` use `.venv` by themselves when it exists,
   so you don't need to activate it. To activate it for your own commands: `.\.venv\Scripts\Activate.ps1`.

2. **Run the tests**:

   ```powershell
   .\.venv\Scripts\python.exe -m pytest -q
   ```

3. **Build**. The version in the zip's name comes from `VERSION`:

   ```powershell
   python tools/build_windows_exe.py windist
   ```

   `windist\` then holds `sftp-tools-<version>-windows.zip` (SFTP-Tools.exe, LICENSE, THIRD-PARTY-NOTICES.txt and
   MANUAL.md) and its `.sha256`. `windist/` is ignored by git.

4. **Check the zip against its checksum**: the two hashes printed must be the same:

   ```powershell
   (Get-FileHash windist\sftp-tools-<version>-windows.zip -Algorithm SHA256).Hash.ToLower()
   Get-Content windist\sftp-tools-<version>-windows.zip.sha256
   ```

5. **Unzip and run it**:

   ```powershell
   Expand-Archive windist\sftp-tools-<version>-windows.zip windist\test -Force
   .\windist\test\SFTP-Tools.exe
   ```

   Connect to the server once, and click **Logs** to check that the log has no new errors.

To build the version you are about to release, run `python tools/release.py patch --no-push` first: it sets the
version, commits and tags without pushing. Then build as above, test, and push the two commands it prints. If the
build is not good, undo the tag as described below.

## If something goes wrong

- **The script stops before committing**: fix what it says and run it again; nothing was changed.
- **Tagged but not pushed, and you want to undo it**:

  ```powershell
  git tag -d v<version>
  git reset --soft HEAD~1
  ```

  The version change and CHANGELOG are then uncommitted again; run `git restore --staged .` and
  `git checkout -- VERSION sftp_tools/__init__.py` to put the version back.
- **The workflow failed after pushing**: fix the problem, then release the next patch version. Don't move a
  tag that has been pushed.
