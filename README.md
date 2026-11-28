# tadqiq

> DAX Query View tests check your DAX; tadqiq checks your data, every day, in Fabric.

`tadqiq` (Arabic تدقيق, "audit") is a Python library for data-quality checks on
deployed Power BI / Microsoft Fabric semantic models: model-vs-source
reconciliation, column and measure checks, and drift guards.

**Status:** pre-alpha. Version 0.0.1 only reserves the name; there is no
functionality yet. Spike findings are recorded in [`docs/notes`](docs/notes).

```bash
pip install tadqiq
python -c "import tadqiq; print(tadqiq.__version__)"
```

## License

MIT
