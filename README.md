# OHLCV Market Data Cache (`ohlcv-data` branch)

Complete verified **Upstox V3** OHLCV cache for **Nifty 500 stocks priced ₹300–₹3,000 (`304` stocks)** plus **17 NSE sector indices**:

- `upstox_5m_5y_304stocks.tar.gz.part_00..06` (`307 MB` total) — 5Y `5m` OHLCV (`2022-01` to `2026-12`)
- `upstox_1d_10y_304stocks.tar.gz` (`9.9 MB`) — 10.5Y `1D` OHLCV (`2016-06` to `2026-12`, `304` stocks + `NIFTY_50` + `nifty500_manifest.csv`)
- `nse_indices_5y_1d_1h.tar.gz` (`2.5 MB`) — 17 NSE sector indices (`1D` & `1H`, `2021-10` to `2026-12`)
- `SHA256SUMS.txt` — SHA-256 checksums

## Restore into `data/cache/`
```bash
git fetch origin ohlcv-data
git worktree add /tmp/ohlcv_dl origin/ohlcv-data
mkdir -p data/cache
cat /tmp/ohlcv_dl/upstox_5m_5y_304stocks.tar.gz.part_* > /tmp/upstox_5m_5y_304stocks.tar.gz
(cd /tmp && sha256sum -c /tmp/ohlcv_dl/SHA256SUMS.txt --ignore-missing)
tar -xzf /tmp/upstox_5m_5y_304stocks.tar.gz -C data/cache
tar -xzf /tmp/ohlcv_dl/upstox_1d_10y_304stocks.tar.gz -C data/cache
tar -xzf /tmp/ohlcv_dl/nse_indices_5y_1d_1h.tar.gz -C data/cache
git worktree remove /tmp/ohlcv_dl
rm -f /tmp/upstox_5m_5y_304stocks.tar.gz
```
