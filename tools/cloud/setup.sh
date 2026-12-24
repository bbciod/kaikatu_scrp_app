#!/bin/bash
# クラウド環境（Claude Code のクラウドセッション）で kaikatu_scrp_app を触る準備。
# 環境の設定の「セットアップスクリプト」に同じ中身を入れてもよい。何度動かしても同じ結果になる。
# リポジトリの親フォルダでも、リポジトリの中でも動く。
set -e
REQ=scraper/requirements.txt
[ -f "$REQ" ] || REQ=kaikatu_scrp_app/scraper/requirements.txt
pip install -q -r "$REQ"
# Tesseract 本体（OCR）は入れない。OCR はスクレイプ中にしか使わず、スクレイプはクラウドでは動かないため
# （kaikatsu.jp に繋がらない。2026-12-25 確認）。取得は GitHub Actions か PC で行う（CLAUDE.md の「クラウドで作業するとき」）。
