# Security and privacy boundary

desktop-klee is a local-first demo. It can call an OpenAI-compatible endpoint, but it does not provide a hosted service or a shared project API key.

## API keys and configuration

- Copy `config/settings.example.json` to a local `config/settings.json` or use the packaged app's user configuration directory.
- Put the key only in the ignored local settings file; never commit it, paste it into an issue, or include it in a screenshot.
- The application sends requests only to the configured `ai.base_url`. Review that URL before enabling chat or food judging.
- If no key is configured, local animation, hunger, affection, and file handling still work; LLM features are disabled or fall back to local behavior.

## Desktop file access

- By default, the file-eater scans only the user's Desktop and the common OneDrive Desktop redirect.
- A user may explicitly configure additional directories through `file_eater.scan_paths`; avoid adding broad locations such as the whole home directory.
- Only regular `.txt` files whose names contain `食物` and whose size is below 2 KB are eligible.
- The first non-empty file may have its first 40 characters sent to the configured LLM for food judging. Disable `file_eater.enable_judge` if that is not acceptable.

## Consuming files

- An eaten file is moved into the project-local `data/trash/` directory, not the Windows recycle bin.
- Name collisions receive a timestamped suffix; existing files are not silently overwritten.
- `data/` is ignored by Git. Review or remove files there using normal filesystem tools after confirming their contents.

## Reporting a vulnerability

Please use a private security channel if one is configured for the repository. Otherwise, open an issue without secrets or private data and write only enough detail to reproduce the problem. Until a private channel is available, do not publish credentials, personal desktop-file contents, or exploit code.

