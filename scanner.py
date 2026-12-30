name: Daily Market Scanner

on:
  schedule:
    # Runs Monday-Friday at 22:00 UTC (2:00 PM PST / 5:00 PM EST, right after market close)
    - cron: '0 22 * * 1-5'
  workflow_dispatch: # Lets you trigger it manually anytime

jobs:
  run-scanner:
    runs-on: ubuntu-latest
    steps:
      - name: Checkout code
        uses: actions/checkout@v4

      - name: Set up Python
        uses: actions/setup-python@v5
        with:
          python-version: '3.11'

      - name: Install dependencies
        run: pip install yfinance pandas

      - name: Run scanner
        run: python scanner.py
