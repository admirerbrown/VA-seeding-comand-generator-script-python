# VA Core Command Bundle

A standalone, plug-and-play package providing the command generation and validation logic for seeding VA-history files (CAS, INSX, BMPERFSUM) others to be added soon. 

## Features

- Drop-in replacements for the original `Validator` and `CommandGenerator` classes
- Configurable directory paths via `.env` or environment variables
- Works with single Excel workbooks or entire directories
- Minimal dependency set and isolated virtual environment

## Quick Start

1. **Clone and branch**
   ```bash
   git clone <repo-url>
   cd VA_command_generator
   git checkout feature/core-migration
   ```

2. **Create & activate virtual environment**
   ```bash
   python3 -m venv .venv
   source .venv/bin/activate
   pip install -r requirements.txt
   ```

3. **Configure directories**
   Update `.env` (or export the variables) so the validator and generator know where to find Excel files:
   ```env
   VA_CORE_INPUT_DIR=/path/to/excel_folder
   VA_CORE_CLI_DIR=/path/to/excel_folder
   ```
   Leave them unset to fall back to the legacy defaults.

4. **Run validator**
   ```bash
   python -m core.validator env=dev package_ref=CAS start_date=2401 end_date=2406
   ```

5. **Run command generator**
   ```bash
   python -m core.command_generator \
     --dir_path /home/admirer/Downloads/insx-seeder\
     --env dev \
     --fileVersion 240101 \
     --package_ref CAS \
     --start_date 2401 \
     --end_date 2406
   ```

## Plug-and-Play Usage

Import the classes directly once the environment variables are set:

```python
from core import Validator, CommandGenerator

validator = Validator()
result = validator.validate_from_string("env=dev,package_ref=CAS,start_date=2401,end_date=2406")

generator = CommandGenerator(
    workbook="/path/to/excel_folder",
    env="dev",
    fileversion="240101",
    package_ref="CAS",
    start_date="2401",
    end_date="2406",
)
commands = generator.processWorkbook()
```

## Dependencies

Installed via `requirements.txt`:
- pandas
- loguru
- pydantic
- openpyxl

Use the provided virtual environment or install into your own environment before running the scripts.

## Notes

- `.env` loading is non-destructive—existing environment variables win.
- The package keeps logic identical to the legacy implementation; only paths are configurable.
- Warnings about `runpy` are suppressed via lazy imports in `core/__init__.py`.


currently integrates with n8n workflow automation so only use as standalone when debugging or choice.