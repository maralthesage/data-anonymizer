# Virtual environment setup instructions

## Create and activate the virtual environment

```bash
# Create the virtual environment
python3 -m venv venv

# Activate the virtual environment
source venv/bin/activate  # On macOS/Linux
# or
venv\Scripts\activate  # On Windows
```

## Install dependencies

```bash
# Upgrade pip, setuptools, and wheel
pip install --upgrade pip setuptools wheel

# Install production dependencies
pip install -r requirements.txt

# Install with development dependencies (includes pytest)
pip install -r requirements-dev.txt
```

## Running the CLI

Once the environment is activated, you can use the tool:

```bash
python -m data_synthesizer anonymize input.xlsx --output output.xlsx --privacy medium --seed 42
python -m data_synthesizer inspect input.csv
python -m data_synthesizer create-config config.yaml
```

## Running tests

```bash
pytest
```

## Installation for development

To install the package in editable mode for development:

```bash
pip install -e .
```
