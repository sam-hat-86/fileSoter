/**
 * DataSorter Frontend Constants & UI String Dictionary
 * Single Source of Truth for frontend display strings and product metadata
 */

export const APP_CONSTANTS = {
  APP_NAME: 'DataSorter',
  APP_DISPLAY_NAME: 'データ仕分け',
  APP_TITLE: 'データ仕分けツール - DataSorter',
  AUTHOR: 'sam-hat-86',
  COPYRIGHT: 'Copyright (C) 2026 sam-hat-86. All rights reserved.',
  LOG_PREFIX: 'DataSorter_Log_',
  BUILD_VERSION: '1.0.0',
} as const;

export const UI_STRINGS = {
  // App Bar / Top Header
  TITLE: 'データ仕分けツール - DataSorter',
  SOURCE_LABEL: '元データ選択',
  SELECT_SOURCE_TOOLTIP: '仕分け元のフォルダを選択 (フォルダのドラッグ＆ドロップも可)',
  INCLUDE_SUBFOLDERS_TITLE: 'サブフォルダ内のデータも含めて読み込む',
  INCLUDE_SUBFOLDERS_LABEL: '再帰',
  SORT_ARIA_LABEL: 'データの並び順',
  SORT_TOOLTIP: 'データの並び順を切り替え',
  FILTER_ARIA_LABEL: 'データ種別フィルタ',
  FILTER_TOOLTIP: '表示するデータ種別を絞り込み',

  // Preview Area
  SELECT_DATA_PROMPT: 'データを選択してください',
  NO_DATA_AVAILABLE: '仕分け対象のデータがありません',
  UNSUPPORTED_PREVIEW: 'このデータはプレビュー表示できません（仕分け・削除・外部起動は可能です）',
  RENAME_BUTTON_TITLE: 'データ名を変更 (F2)',
  RENAME_BUTTON_TEXT: '名前変更 (F2)',
  SKIP_BUTTON_TITLE: 'このデータをスキップして次へ (Space)',
  TRASH_BUTTON_TITLE: 'ごみ箱へ送る (Delete / Backspace)',

  // Rename Dialog
  RENAME_DIALOG_TITLE: 'データ名の変更 (拡張子保護)',
  RENAME_INPUT_LABEL: '新しいデータ名（拡張子を除く）',

  // History & Statistics Modal
  HISTORY_COL_DATA_NAME: 'データ名',
  EXPORT_CSV_TITLE: '操作履歴をCSVデータとして保存',
  EXPORT_CSV_BUTTON: 'CSVエクスポート',
  LOG_PREFIX: 'DataSorter_Log_',

  // Notifications
  COPIED_PATH: 'パスをクリップボードにコピーしました',

  // Sort Mode (Move / Copy)
  SORT_MODE_MOVE_DESC: '元ファイルを仕分け先へ移動します',
  SORT_MODE_COPY_DESC: '元ファイルを残して仕分け先へコピーを保存します',
  GUIDE_SORT_MOVE: '仕分け (移動)',
  GUIDE_SORT_COPY: '仕分け (コピー)',
  RENAME_COPY_WARNING: 'コピーモード中です。変更すると元ファイル自体の名前が変わります。',
} as const;
