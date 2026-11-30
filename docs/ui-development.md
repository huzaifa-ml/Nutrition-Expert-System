# Desktop UI development

Run the application with development refresh enabled:

```powershell
python scripts/dev_run.py
```

While the app is open, edits to `assets/theme.qss` and files under `assets/images/` are refreshed in the running process. The Python watcher restarts the application when a `.py` file changes. Close the application normally to stop the watcher.

The normal launch remains `python main.py`; live refresh is opt-in and does not affect normal startup.

## UI assets

- `assets/theme.qss` contains the shared Qt stylesheet.
- `assets/images/` contains local photography and `SOURCES.md` records source and license details.
- `assets/icons/navigation/` contains the consistent SVG sidebar icon set.

Food record photography is intentionally omitted until an image can be matched to the exact active food record. Decorative page photography is not presented as a specific logged food or recommendation.
