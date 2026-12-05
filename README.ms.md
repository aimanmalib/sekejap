<p align="center"><img src="brand/logo-512.png" width="112" height="112" alt="Sekejap"></p>

<h1 align="center">Sekejap</h1>

<p align="center"><a href="LICENSE"><img src="https://img.shields.io/badge/lesen-MIT-f2b84b" alt="Lesen: MIT"></a> <img src="https://img.shields.io/badge/rangkaian-testnet%20sahaja-3a4a60" alt="Testnet sahaja"></p>

<p align="center"><b>Pesanan henti yang tercetus sekejap.</b> · <i>Stop orders that fire in a moment.</i><br>
▶︎ <a href="https://youtu.be/ISTUlPnQxDk"><b>Video demo, 91 s</b></a> (<a href="https://github.com/aimanmalib/sekejap/releases/download/v1.0.0/sekejap-demo.mp4">MP4</a>, Inggeris) · <a href="README.md">English</a> · <a href="docs/hantar/sekejap-deck.pdf">Dek juri (PDF, Inggeris)</a> · Dibina di Malaysia oleh Aiman Malib · Sasa Teguh</p>

Sekejap ialah pesanan stop-loss dan take-profit untuk kolam gaya Uniswap V2 di Base Sepolia. Kontrak reaktif di
Reactive Lasna mendengar peristiwa `Sync` kolam itu; bila harga melintas paras pesanan, ia menghantar callback ke
kontrak buku pesanan di Base Sepolia yang menjual kedudukan itu. Tiada pelayan, tiada bot, tiada cron.

Setiap kaki gelung diukur: swap dihantar, `Sync` dilombong, transaksi reaktif di Lasna, callback dilombong.
Angka hanya dipetik daripada `docs/evidence/` yang ditulis skrip dalam repo ini.

Rangkaian ujian sahaja. Butiran penuh, cara menjalankan dan had: [README.md](README.md) (Inggeris).

Lesen: [MIT](LICENSE).
