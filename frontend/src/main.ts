export {};
import { APP_CONSTANTS, UI_STRINGS } from './constants';

// Types
interface ThumbnailItem {
  index: number;
  name: string;
  thumb_url: string | null;
  is_current: boolean;
}

interface FileInfo {
  name: string;
  stem?: string;
  path: string;
  size: string;
  ext: string;
}

interface FileState {
  has_files: boolean;
  total_files: number;
  current_index: number;
  file_info?: FileInfo | null;
  preview_url?: string | null;
  preview_error?: string | null;
  current_page: number;
  total_pages: number;
  thumbnails: ThumbnailItem[];
  can_undo: boolean;
}

interface PresetItem {
  name: string;
  destinations: string[];
}

interface AppConfig {
  source_dir: string;
  recursive: boolean;
  destinations: string[];
  sort_by?: string;
  filter_type?: string;
  sort_mode?: 'move' | 'copy';
  active_preset?: string;
  presets?: Record<string, PresetItem>;
}

interface InitData {
  config: AppConfig;
  file_state?: FileState | null;
  message?: string;
}

interface ApiResult {
  success: boolean;
  message?: string;
  total?: number;
  source_dir?: string;
  file_state?: FileState;
  destinations?: string[];
  active_preset?: string;
  presets?: Record<string, PresetItem>;
  needs_dest?: boolean;
  slot_index?: number;
  current_page?: number;
  total_pages?: number;
  preview_url?: string | null;
  preview_error?: string | null;
  file_path?: string;
  thumbnails?: Record<string, string | null>;
  csv?: string;
  sort_mode?: 'move' | 'copy';
}

interface TopDest {
  name: string;
  count: number;
}

interface LogEntry {
  timestamp: string;
  action: string;
  file_name: string;
  dest_path: string;
  slot_index?: number;
  ext?: string;
  src_path?: string;
}

interface AnalyticsData {
  total_actions: number;
  total_sorted: number;
  total_moved?: number;
  total_copied?: number;
  total_trashed: number;
  total_undone: number;
  total_skipped: number;
  today_count: number;
  top_destinations: TopDest[];
  top_extensions: { ext: string; count: number }[];
  recent_entries: LogEntry[];
}

interface PyWebViewAPI {
  get_init_data(): Promise<InitData>;
  select_folder(title?: string): Promise<string | null>;
  load_source(source_dir: string, recursive: boolean): Promise<ApiResult>;
  toggle_recursive(recursive: boolean): Promise<ApiResult>;
  set_sort_and_filter(sort_by: string, filter_type: string): Promise<ApiResult>;
  set_sort_mode(sort_mode: 'move' | 'copy'): Promise<ApiResult>;
  select_preset(preset_id: string): Promise<ApiResult>;
  save_preset(preset_id: string, name: string): Promise<ApiResult>;
  delete_preset(preset_id: string): Promise<ApiResult>;
  set_slot_destination(slot_index: number, dest_dir: string): Promise<ApiResult>;
  pick_and_set_slot(slot_index: number): Promise<ApiResult>;
  add_slot(): Promise<ApiResult>;
  remove_slot(slot_index: number): Promise<ApiResult>;
  sort_to(slot_index: number): Promise<ApiResult>;
  trash_current(): Promise<ApiResult>;
  rename_current_file(new_stem: string): Promise<ApiResult>;
  reveal_in_explorer(): Promise<ApiResult>;
  open_external(): Promise<ApiResult>;
  consume_dropped_paths(target_type: string, slot_index?: number, fallback_path?: string): Promise<ApiResult>;
  undo(): Promise<ApiResult>;
  skip_file(): Promise<ApiResult>;
  next_file(): Promise<ApiResult>;
  prev_file(): Promise<ApiResult>;
  jump_to(index: number): Promise<ApiResult>;
  change_page(delta: number): Promise<ApiResult>;
  fetch_current_preview(): Promise<ApiResult>;
  fetch_thumbnails_chunk(indices: number[]): Promise<ApiResult>;
  get_log_analytics(): Promise<AnalyticsData>;
  export_csv_log(): Promise<ApiResult>;
  clear_activity_log(): Promise<ApiResult>;
  open_config_folder(): Promise<ApiResult>;
}

declare global {
  interface Window {
    pywebview?: {
      api: PyWebViewAPI;
    };
  }
}

function createSvgIcon(pathDList: string[], lines?: [number, number, number, number][]): SVGSVGElement {
  const svgNs = 'http://www.w3.org/2000/svg';
  const svg = document.createElementNS(svgNs, 'svg');
  svg.setAttribute('class', 'icon');
  svg.setAttribute('viewBox', '0 0 24 24');
  svg.setAttribute('fill', 'none');
  svg.setAttribute('stroke', 'currentColor');
  svg.setAttribute('stroke-width', '2');

  for (const d of pathDList) {
    const path = document.createElementNS(svgNs, 'path');
    path.setAttribute('d', d);
    svg.appendChild(path);
  }
  if (lines) {
    for (const [x1, y1, x2, y2] of lines) {
      const line = document.createElementNS(svgNs, 'line');
      line.setAttribute('x1', String(x1));
      line.setAttribute('y1', String(y1));
      line.setAttribute('x2', String(x2));
      line.setAttribute('y2', String(y2));
      svg.appendChild(line);
    }
  }
  return svg;
}

class DataSorterApp {
  private config: AppConfig = {
    source_dir: '',
    recursive: false,
    destinations: ['', '', '', ''],
    sort_by: 'name_asc',
    filter_type: 'all',
    sort_mode: 'move',
    active_preset: 'default',
    presets: {
      default: { name: 'デフォルト', destinations: ['', '', '', ''] }
    }
  };
  private fileState: FileState | null = null;
  private renderSessionId = 0;

  // Zoom, Pan & View-Only 0ms Rotation
  private zoomScale = 1.0;
  private panX = 0;
  private panY = 0;
  private rotationDeg = 0;
  private isDragging = false;
  private startMouseX = 0;
  private startMouseY = 0;

  // DOM Elements
  private btnSelectSource!: HTMLButtonElement;
  private sourcePathDisplay!: HTMLSpanElement;
  private chkRecursive!: HTMLInputElement;
  private selSort!: HTMLSelectElement;
  private selFilter!: HTMLSelectElement;
  private btnReload!: HTMLButtonElement;
  private btnAnalytics!: HTMLButtonElement;
  private btnUndo!: HTMLButtonElement;
  private countCurrent!: HTMLSpanElement;
  private countTotal!: HTMLSpanElement;

  private previewContainer!: HTMLElement;
  private dropOverlay!: HTMLDivElement;
  private previewViewport!: HTMLDivElement;
  private previewStage!: HTMLDivElement;
  private mainPreviewImg!: HTMLImageElement;
  private previewPlaceholder!: HTMLDivElement;
  private previewPlaceholderText!: HTMLParagraphElement;
  private previewErrorDetail!: HTMLParagraphElement;
  private fileNameDisplay!: HTMLSpanElement;
  private fileMetaDisplay!: HTMLSpanElement;
  private btnRotateLeft!: HTMLButtonElement;
  private btnRotateRight!: HTMLButtonElement;
  private btnRename!: HTMLButtonElement;
  private btnRevealExplorer!: HTMLButtonElement;
  private btnOpenExternal!: HTMLButtonElement;
  private btnZoomReset!: HTMLButtonElement;

  private pageControls!: HTMLDivElement;
  private btnPrevPage!: HTMLButtonElement;
  private btnNextPage!: HTMLButtonElement;
  private pageIndicator!: HTMLSpanElement;

  private sidebarDestinations!: HTMLElement;
  private radioModeMove!: HTMLInputElement;
  private radioModeCopy!: HTMLInputElement;
  private modeDescription!: HTMLParagraphElement;
  private guideSortAction!: HTMLSpanElement;

  private selPreset!: HTMLSelectElement;
  private btnPresetOverwrite!: HTMLButtonElement;
  private btnPresetNew!: HTMLButtonElement;
  private btnPresetDelete!: HTMLButtonElement;

  private slotsList!: HTMLDivElement;
  private btnAddSlot!: HTMLButtonElement;
  private btnSkip!: HTMLButtonElement;
  private btnTrash!: HTMLButtonElement;

  private thumbnailContainer!: HTMLElement;
  private thumbnailStrip!: HTMLDivElement;
  private statusBarMessage!: HTMLDivElement;
  private toastContainer!: HTMLDivElement;

  // Analytics & Modal Dialog Elements
  private analyticsDialog!: HTMLDialogElement;
  private btnCloseModal!: HTMLButtonElement;
  private btnCloseModalBottom!: HTMLButtonElement;
  private btnExportCsv!: HTMLButtonElement;
  private btnClearLogs!: HTMLButtonElement;
  private dialogStatusMessage!: HTMLSpanElement;
  private kpiTotalMoved!: HTMLSpanElement;
  private kpiTotalCopied!: HTMLSpanElement;
  private kpiTodayCount!: HTMLSpanElement;
  private kpiTotalTrashed!: HTMLSpanElement;
  private kpiTotalUndone!: HTMLSpanElement;
  private destBarList!: HTMLDivElement;
  private logTableBody!: HTMLTableSectionElement;

  private confirmClearDialog!: HTMLDialogElement;
  private renameDialog!: HTMLDialogElement;
  private renameCopyWarning!: HTMLParagraphElement;
  private btnRenameConfirm!: HTMLButtonElement;
  private inputRenameStem!: HTMLInputElement;
  private renameExtBadge!: HTMLSpanElement;
  private presetDialog!: HTMLDialogElement;
  private inputPresetName!: HTMLInputElement;

  private btnAbout!: HTMLButtonElement;
  private appVersionBadge!: HTMLSpanElement;
  private aboutDialog!: HTMLDialogElement;
  private aboutVersionText!: HTMLSpanElement;
  private aboutAuthorText!: HTMLSpanElement;
  private aboutCopyrightText!: HTMLParagraphElement;
  private btnOpenConfigDir!: HTMLButtonElement;

  public init() {
    document.title = APP_CONSTANTS.APP_TITLE;
    this.bindDOMElements();
    this.setupEventListeners();
    this.waitForPyWebView();
  }

  private bindDOMElements() {
    this.btnSelectSource = document.getElementById('btn-select-source') as HTMLButtonElement;
    this.sourcePathDisplay = document.getElementById('source-path-display') as HTMLSpanElement;
    this.chkRecursive = document.getElementById('chk-recursive') as HTMLInputElement;
    this.selSort = document.getElementById('sel-sort') as HTMLSelectElement;
    this.selFilter = document.getElementById('sel-filter') as HTMLSelectElement;
    this.btnReload = document.getElementById('btn-reload') as HTMLButtonElement;
    this.btnAnalytics = document.getElementById('btn-analytics') as HTMLButtonElement;
    this.btnUndo = document.getElementById('btn-undo') as HTMLButtonElement;
    this.countCurrent = document.getElementById('count-current') as HTMLSpanElement;
    this.countTotal = document.getElementById('count-total') as HTMLSpanElement;

    this.previewContainer = document.getElementById('preview-container') as HTMLElement;
    this.dropOverlay = document.getElementById('drop-overlay') as HTMLDivElement;
    this.previewViewport = document.getElementById('preview-viewport') as HTMLDivElement;
    this.previewStage = document.getElementById('preview-stage') as HTMLDivElement;
    this.mainPreviewImg = document.getElementById('main-preview-img') as HTMLImageElement;
    this.previewPlaceholder = document.getElementById('preview-placeholder') as HTMLDivElement;
    this.previewPlaceholderText = document.getElementById('preview-placeholder-text') as HTMLParagraphElement;
    this.previewErrorDetail = document.getElementById('preview-error-detail') as HTMLParagraphElement;
    this.fileNameDisplay = document.getElementById('file-name-display') as HTMLSpanElement;
    this.fileMetaDisplay = document.getElementById('file-meta-display') as HTMLSpanElement;
    this.btnRotateLeft = document.getElementById('btn-rotate-left') as HTMLButtonElement;
    this.btnRotateRight = document.getElementById('btn-rotate-right') as HTMLButtonElement;
    this.btnRename = document.getElementById('btn-rename') as HTMLButtonElement;
    this.btnRevealExplorer = document.getElementById('btn-reveal-explorer') as HTMLButtonElement;
    this.btnOpenExternal = document.getElementById('btn-open-external') as HTMLButtonElement;
    this.btnZoomReset = document.getElementById('btn-zoom-reset') as HTMLButtonElement;

    this.pageControls = document.getElementById('page-controls') as HTMLDivElement;
    this.btnPrevPage = document.getElementById('btn-prev-page') as HTMLButtonElement;
    this.btnNextPage = document.getElementById('btn-next-page') as HTMLButtonElement;
    this.pageIndicator = document.getElementById('page-indicator') as HTMLSpanElement;

    this.sidebarDestinations = document.querySelector('.sidebar-destinations') as HTMLElement;
    this.radioModeMove = document.getElementById('mode-move') as HTMLInputElement;
    this.radioModeCopy = document.getElementById('mode-copy') as HTMLInputElement;
    this.modeDescription = document.getElementById('mode-description') as HTMLParagraphElement;
    this.guideSortAction = document.getElementById('guide-sort-action') as HTMLSpanElement;

    this.selPreset = document.getElementById('sel-preset') as HTMLSelectElement;
    this.btnPresetOverwrite = document.getElementById('btn-preset-overwrite') as HTMLButtonElement;
    this.btnPresetNew = document.getElementById('btn-preset-new') as HTMLButtonElement;
    this.btnPresetDelete = document.getElementById('btn-preset-delete') as HTMLButtonElement;

    this.slotsList = document.getElementById('slots-list') as HTMLDivElement;
    this.btnAddSlot = document.getElementById('btn-add-slot') as HTMLButtonElement;
    this.btnSkip = document.getElementById('btn-skip') as HTMLButtonElement;
    this.btnTrash = document.getElementById('btn-trash') as HTMLButtonElement;

    this.thumbnailContainer = document.querySelector('.thumbnail-strip-container') as HTMLElement;
    this.thumbnailStrip = document.getElementById('thumbnail-strip') as HTMLDivElement;
    this.statusBarMessage = document.getElementById('status-bar-message') as HTMLDivElement;
    this.toastContainer = document.getElementById('toast-container') as HTMLDivElement;

    this.analyticsDialog = document.getElementById('analytics-dialog') as HTMLDialogElement;
    this.btnCloseModal = document.getElementById('btn-close-modal') as HTMLButtonElement;
    this.btnCloseModalBottom = document.getElementById('btn-close-modal-bottom') as HTMLButtonElement;
    this.btnExportCsv = document.getElementById('btn-export-csv') as HTMLButtonElement;
    this.btnClearLogs = document.getElementById('btn-clear-logs') as HTMLButtonElement;
    this.dialogStatusMessage = document.getElementById('dialog-status-message') as HTMLSpanElement;
    this.kpiTotalMoved = document.getElementById('kpi-total-moved') as HTMLSpanElement;
    this.kpiTotalCopied = document.getElementById('kpi-total-copied') as HTMLSpanElement;
    this.kpiTodayCount = document.getElementById('kpi-today-count') as HTMLSpanElement;
    this.kpiTotalTrashed = document.getElementById('kpi-total-trashed') as HTMLSpanElement;
    this.kpiTotalUndone = document.getElementById('kpi-total-undone') as HTMLSpanElement;
    this.destBarList = document.getElementById('dest-bar-list') as HTMLDivElement;
    this.logTableBody = document.getElementById('log-table-body') as HTMLTableSectionElement;

    this.confirmClearDialog = document.getElementById('confirm-clear-dialog') as HTMLDialogElement;
    this.renameDialog = document.getElementById('rename-dialog') as HTMLDialogElement;
    this.renameCopyWarning = document.getElementById('rename-copy-warning') as HTMLParagraphElement;
    this.btnRenameConfirm = document.getElementById('btn-rename-confirm') as HTMLButtonElement;
    this.inputRenameStem = document.getElementById('input-rename-stem') as HTMLInputElement;
    this.renameExtBadge = document.getElementById('rename-ext-badge') as HTMLSpanElement;
    this.presetDialog = document.getElementById('preset-dialog') as HTMLDialogElement;
    this.inputPresetName = document.getElementById('input-preset-name') as HTMLInputElement;

    this.btnAbout = document.getElementById('btn-about') as HTMLButtonElement;
    this.appVersionBadge = document.getElementById('app-version-badge') as HTMLSpanElement;
    this.aboutDialog = document.getElementById('about-dialog') as HTMLDialogElement;
    this.aboutVersionText = document.getElementById('about-version-text') as HTMLSpanElement;
    this.aboutAuthorText = document.getElementById('about-author-text') as HTMLSpanElement;
    this.aboutCopyrightText = document.getElementById('about-copyright-text') as HTMLParagraphElement;
    this.btnOpenConfigDir = document.getElementById('btn-open-config-dir') as HTMLButtonElement;

    // Populate dynamic product constants
    this.appVersionBadge.textContent = `v${APP_CONSTANTS.BUILD_VERSION}`;
    this.aboutVersionText.textContent = `Version ${APP_CONSTANTS.BUILD_VERSION}`;
    this.aboutAuthorText.textContent = `Publisher: ${APP_CONSTANTS.AUTHOR}`;
    this.aboutCopyrightText.textContent = APP_CONSTANTS.COPYRIGHT;

    // Modern Web Guidance: Light-dismiss fallback with pointerdown/pointerup area detection
    if (!('closedBy' in HTMLDialogElement.prototype)) {
      const setupLightDismiss = (dialog: HTMLDialogElement) => {
        let pressedOutside = false;
        const isOutside = (e: PointerEvent) => {
          const rect = dialog.getBoundingClientRect();
          return (
            e.clientX < rect.left ||
            e.clientX > rect.right ||
            e.clientY < rect.top ||
            e.clientY > rect.bottom
          );
        };
        dialog.addEventListener('pointerdown', (e) => {
          pressedOutside = isOutside(e);
        });
        dialog.addEventListener('pointerup', (e) => {
          if (pressedOutside && isOutside(e)) {
            dialog.close();
          }
          pressedOutside = false;
        });
      };
      setupLightDismiss(this.analyticsDialog);
      setupLightDismiss(this.confirmClearDialog);
      setupLightDismiss(this.renameDialog);
      setupLightDismiss(this.presetDialog);
      setupLightDismiss(this.aboutDialog);
    }
  }

  private setupEventListeners() {
    // Top Bar Actions
    this.btnSelectSource.addEventListener('click', () => this.handlePickSource());
    this.chkRecursive.addEventListener('change', () => this.handleToggleRecursive());
    this.selSort.addEventListener('change', () => this.handleSortOrFilterChange());
    this.selFilter.addEventListener('change', () => this.handleSortOrFilterChange());
    this.btnReload.addEventListener('click', () => this.handleReload());
    this.btnAnalytics.addEventListener('click', () => this.handleOpenAnalytics());
    this.btnUndo.addEventListener('click', () => this.handleUndo());
    this.btnAbout.addEventListener('click', () => this.aboutDialog.showModal());
    this.btnOpenConfigDir.addEventListener('click', async () => {
      const res = await window.pywebview?.api.open_config_folder();
      if (res?.message) {
        this.showToast(res.message, res.success ? 'info' : 'danger');
      }
    });

    // Analytics Modal
    this.btnCloseModal.addEventListener('click', () => this.handleCloseAnalytics());
    this.btnCloseModalBottom.addEventListener('click', () => this.handleCloseAnalytics());
    this.btnExportCsv.addEventListener('click', () => this.handleExportCsv());
    this.btnClearLogs.addEventListener('click', () => this.handleClearLogs());

    // Preview Quick Actions (Rotate, Rename, Explorer, External, Zoom Reset)
    this.btnRotateLeft.addEventListener('click', () => this.rotateView(-90));
    this.btnRotateRight.addEventListener('click', () => this.rotateView(90));
    this.btnRename.addEventListener('click', () => this.handleOpenRename());
    this.btnRevealExplorer.addEventListener('click', () => this.handleRevealExplorer());
    this.btnOpenExternal.addEventListener('click', () => this.handleOpenExternal());

    // Zoom & Pan Viewport
    this.previewViewport.addEventListener('wheel', (e) => this.handleWheel(e), { passive: false });
    this.previewViewport.addEventListener('mousedown', (e) => this.handleMouseDown(e));
    window.addEventListener('mousemove', (e) => this.handleMouseMove(e));
    window.addEventListener('mouseup', () => this.handleMouseUp());
    this.previewViewport.addEventListener('dblclick', () => this.resetZoom());
    this.btnZoomReset.addEventListener('click', () => this.resetZoom());

    // Page Controls
    this.btnPrevPage.addEventListener('click', () => this.changePage(-1));
    this.btnNextPage.addEventListener('click', () => this.changePage(1));

    // Sort Mode Radio Controls
    this.radioModeMove.addEventListener('change', () => this.handleSortModeChange('move'));
    this.radioModeCopy.addEventListener('change', () => this.handleSortModeChange('copy'));

    // Preset Controls
    this.selPreset.addEventListener('change', () => this.handleSelectPreset());
    this.btnPresetOverwrite.addEventListener('click', () => this.handleOverwritePreset());
    this.btnPresetNew.addEventListener('click', () => this.handleOpenNewPreset());
    this.btnPresetDelete.addEventListener('click', () => this.handleDeletePreset());

    // Sidebar & Quick Actions
    this.btnAddSlot.addEventListener('click', () => this.handleAddSlot());
    this.btnSkip.addEventListener('click', () => this.handleSkip());
    this.btnTrash.addEventListener('click', () => this.handleTrash());

    // Drag & Drop on Preview Area (Load Source Directory)
    this.previewContainer.addEventListener('dragover', (e) => {
      e.preventDefault();
      this.dropOverlay.classList.remove('hidden');
    });
    this.previewContainer.addEventListener('dragleave', (e) => {
      if (e.relatedTarget && this.previewContainer.contains(e.relatedTarget as Node)) return;
      this.dropOverlay.classList.add('hidden');
    });
    this.previewContainer.addEventListener('drop', (e) => {
      e.preventDefault();
      this.dropOverlay.classList.add('hidden');
      this.handleDropOnSource();
    });

    // Thumbnail Strip horizontal scroll with mouse wheel
    if (this.thumbnailContainer) {
      this.thumbnailContainer.addEventListener('wheel', (e) => {
        if (e.deltaY !== 0) {
          e.preventDefault();
          this.thumbnailContainer.scrollLeft += e.deltaY;
        }
      }, { passive: false });
    }

    // Keyboard Shortcuts
    window.addEventListener('keydown', (e) => this.handleKeyDown(e));
  }

  private waitForPyWebView() {
    if (window.pywebview && window.pywebview.api) {
      this.onBackendReady();
    } else {
      window.addEventListener('pywebviewready', () => this.onBackendReady());
    }
  }

  private async onBackendReady() {
    const api = window.pywebview?.api;
    if (!api) return;

    try {
      const initData = await api.get_init_data();
      this.config = { ...this.config, ...initData.config };
      this.renderConfig();
      if (initData.file_state) {
        this.renderFileState(initData.file_state);
      }
      if (initData.message) {
        this.showToast(initData.message, 'info');
      }
      this.setStatus('準備完了');
    } catch (err) {
      console.error('Error during init:', err);
      this.showToast(`初期化エラー: ${err}`, 'danger');
    }
  }

  private isAnyDialogOpen(): boolean {
    return Boolean(
      (this.analyticsDialog && this.analyticsDialog.open) ||
      (this.confirmClearDialog && this.confirmClearDialog.open) ||
      (this.renameDialog && this.renameDialog.open) ||
      (this.presetDialog && this.presetDialog.open) ||
      (this.aboutDialog && this.aboutDialog.open)
    );
  }

  // --- Keyboard Handler ---
  private handleKeyDown(e: KeyboardEvent) {
    // Guard: If native dialog is open, let native dialog handle keys (Esc, Enter, Tab)
    if (this.isAnyDialogOpen()) {
      return;
    }

    const targetEl = e.target as HTMLElement | null;
    const targetTag = targetEl?.tagName?.toLowerCase();
    const targetType = targetEl instanceof HTMLInputElement ? targetEl.type : '';
    if (
      targetTag === 'textarea' ||
      targetTag === 'select' ||
      (targetTag === 'input' && targetType !== 'radio' && targetType !== 'checkbox')
    ) {
      return;
    }

    // Preserve native arrow-key navigation when a radio button has keyboard focus
    if (
      targetTag === 'input' &&
      targetType === 'radio' &&
      (e.key === 'ArrowLeft' || e.key === 'ArrowRight' || e.key === 'ArrowUp' || e.key === 'ArrowDown')
    ) {
      return;
    }

    const api = window.pywebview?.api;
    if (!api) return;

    // 1. Sort to Slots (Keys 1-9, 0)
    if (!e.ctrlKey && !e.metaKey && !e.altKey) {
      let slotIdx = -1;
      if (e.code >= 'Digit1' && e.code <= 'Digit9') {
        slotIdx = parseInt(e.code.replace('Digit', ''), 10) - 1;
      } else if (e.code >= 'Numpad1' && e.code <= 'Numpad9') {
        slotIdx = parseInt(e.code.replace('Numpad', ''), 10) - 1;
      } else if (e.code === 'Digit0' || e.code === 'Numpad0') {
        slotIdx = 9;
      } else if (/^[1-9]$/.test(e.key)) {
        slotIdx = parseInt(e.key, 10) - 1;
      } else if (e.key === '0') {
        slotIdx = 9;
      }

      if (slotIdx >= 0 && slotIdx < this.config.destinations.length) {
        e.preventDefault();
        this.flashSlotButton(slotIdx);
        this.handleSortToSlot(slotIdx);
        return;
      }
    }

    // 2. Multi-page navigation (Arrow Left/Up: Prev, Arrow Right/Down: Next)
    if (e.key === 'ArrowLeft' || e.key === 'ArrowUp') {
      e.preventDefault();
      this.changePage(-1);
      return;
    }
    if (e.key === 'ArrowRight' || e.key === 'ArrowDown') {
      e.preventDefault();
      this.changePage(1);
      return;
    }

    // 3. Skip File (Space)
    if (e.code === 'Space') {
      e.preventDefault();
      this.handleSkip();
      return;
    }

    // 4. File Navigation (Tab: Next, Shift+Tab: Prev)
    if (e.key === 'Tab') {
      e.preventDefault();
      if (e.shiftKey) {
        this.handlePrevFile();
      } else {
        this.handleNextFile();
      }
      return;
    }

    // 5. Trash / Delete (Delete / Backspace)
    if (e.key === 'Delete' || e.key === 'Backspace') {
      e.preventDefault();
      this.handleTrash();
      return;
    }

    // 6. Undo (Ctrl+Z / Meta+Z)
    if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'z') {
      e.preventDefault();
      this.handleUndo();
      return;
    }

    // 7. View-Only 0ms Rotation (R / Shift+R)
    if (!e.ctrlKey && !e.metaKey && e.key.toLowerCase() === 'r') {
      e.preventDefault();
      this.rotateView(e.shiftKey ? -90 : 90);
      return;
    }

    // 8. In-place Rename (F2)
    if (e.key === 'F2') {
      e.preventDefault();
      this.handleOpenRename();
      return;
    }

    // 9. Reveal in Explorer (E)
    if (!e.ctrlKey && !e.metaKey && e.key.toLowerCase() === 'e') {
      e.preventDefault();
      this.handleRevealExplorer();
      return;
    }

    // 10. Open in Default External App (Enter)
    if (e.key === 'Enter') {
      e.preventDefault();
      this.handleOpenExternal();
      return;
    }
  }

  // --- Zoom, Pan & 0ms View-Only Rotation ---
  private handleWheel(e: WheelEvent) {
    e.preventDefault();
    const zoomFactor = 1.15;
    if (e.deltaY < 0) {
      this.zoomScale = Math.min(5.0, this.zoomScale * zoomFactor);
    } else {
      this.zoomScale = Math.max(0.3, this.zoomScale / zoomFactor);
    }
    this.updateTransform();
  }

  private handleMouseDown(e: MouseEvent) {
    if (e.button !== 0) return;
    this.isDragging = true;
    this.startMouseX = e.clientX - this.panX;
    this.startMouseY = e.clientY - this.panY;
  }

  private handleMouseMove(e: MouseEvent) {
    if (!this.isDragging) return;
    this.panX = e.clientX - this.startMouseX;
    this.panY = e.clientY - this.startMouseY;
    this.updateTransform();
  }

  private handleMouseUp() {
    this.isDragging = false;
  }

  private rotateView(deltaDeg: number) {
    if (!this.fileState?.has_files) return;
    this.rotationDeg = (this.rotationDeg + deltaDeg + 360) % 360;
    this.updateTransform();
    this.setStatus(`プレビューを ${this.rotationDeg}° 回転しました (表示のみ)`);
  }

  private resetZoom() {
    this.zoomScale = 1.0;
    this.panX = 0;
    this.panY = 0;
    this.rotationDeg = 0;
    this.updateTransform();
  }

  private updateTransform() {
    this.previewStage.style.transform = `translate(${this.panX}px, ${this.panY}px) scale(${this.zoomScale}) rotate(${this.rotationDeg}deg)`;
    const rotSuffix = this.rotationDeg !== 0 ? ` (${this.rotationDeg}°)` : '';
    this.btnZoomReset.textContent = `${Math.round(this.zoomScale * 100)}%${rotSuffix}`;
  }

  // --- Analytics Modal ---
  private async handleOpenAnalytics() {
    const api = window.pywebview?.api;
    if (!api) return;
    try {
      this.dialogStatusMessage.textContent = '';
      const data = await api.get_log_analytics();
      this.renderAnalytics(data);
      this.analyticsDialog.showModal();
    } catch (err) {
      this.showToast(`ログ読み込みエラー: ${err}`, 'danger');
    }
  }

  private handleCloseAnalytics() {
    this.analyticsDialog.close();
  }

  private setDialogStatus(msg: string) {
    this.dialogStatusMessage.textContent = msg;
    setTimeout(() => {
      if (this.dialogStatusMessage.textContent === msg) {
        this.dialogStatusMessage.textContent = '';
      }
    }, 3000);
  }

  private async handleExportCsv() {
    const api = window.pywebview?.api;
    if (!api) return;
    try {
      const res = await api.export_csv_log();
      if (res.csv) {
        const blob = new Blob([res.csv], { type: 'text/csv;charset=utf-8;' });
        const url = URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url;
        a.download = `${UI_STRINGS.LOG_PREFIX}${new Date().toISOString().slice(0, 10)}.csv`;
        a.click();
        URL.revokeObjectURL(url);
        this.setDialogStatus('CSVをエクスポートしました');
      }
    } catch (err) {
      this.setDialogStatus(`CSV出力エラー: ${err}`);
    }
  }

  private async handleClearLogs() {
    this.confirmClearDialog.returnValue = '';
    this.confirmClearDialog.showModal();

    const onConfirmClose = async () => {
      this.confirmClearDialog.removeEventListener('close', onConfirmClose);
      if (this.confirmClearDialog.returnValue === 'confirm') {
        this.confirmClearDialog.returnValue = '';
        const api = window.pywebview?.api;
        if (!api) return;
        await api.clear_activity_log();
        const data = await api.get_log_analytics();
        this.renderAnalytics(data);
        this.setDialogStatus('ログをクリアしました');
      }
    };
    this.confirmClearDialog.addEventListener('close', onConfirmClose);
  }

  private renderAnalytics(data: AnalyticsData) {
    const movedCount = data.total_moved ?? data.total_sorted;
    const copiedCount = data.total_copied ?? 0;
    this.kpiTotalMoved.textContent = String(movedCount);
    this.kpiTotalCopied.textContent = String(copiedCount);
    this.kpiTodayCount.textContent = String(data.today_count);
    this.kpiTotalTrashed.textContent = String(data.total_trashed);
    this.kpiTotalUndone.textContent = String(data.total_undone);

    if (data.top_destinations.length === 0) {
      const p = document.createElement('p');
      p.className = 'empty-state-text';
      p.textContent = 'まだ仕分け履歴がありません';
      this.destBarList.replaceChildren(p);
    } else {
      const maxCount = Math.max(...data.top_destinations.map(d => d.count), 1);
      const barItems = data.top_destinations.map((item) => {
        const pct = Math.round((item.count / maxCount) * 100);
        const barItem = document.createElement('div');
        barItem.className = 'dest-bar-item';

        const infoDiv = document.createElement('div');
        infoDiv.className = 'dest-bar-info';

        const nameSpan = document.createElement('span');
        nameSpan.className = 'dest-name';
        nameSpan.textContent = item.name;

        const countSpan = document.createElement('span');
        countSpan.className = 'dest-count';
        countSpan.textContent = `${item.count} 件`;

        infoDiv.append(nameSpan, countSpan);

        const trackDiv = document.createElement('div');
        trackDiv.className = 'dest-bar-track';

        const fillDiv = document.createElement('div');
        fillDiv.className = 'dest-bar-fill';
        fillDiv.style.inlineSize = `${pct}%`;

        trackDiv.appendChild(fillDiv);
        barItem.append(infoDiv, trackDiv);
        return barItem;
      });
      this.destBarList.replaceChildren(...barItems);
    }

    if (data.recent_entries.length === 0) {
      const tr = document.createElement('tr');
      const td = document.createElement('td');
      td.colSpan = 4;
      td.className = 'empty-state-text';
      td.textContent = '記録された操作がありません';
      tr.appendChild(td);
      this.logTableBody.replaceChildren(tr);
    } else {
      const rows = data.recent_entries.map((e) => {
        const tr = document.createElement('tr');
        const badgeClass =
          e.action === 'copy'
            ? 'badge-copy'
            : e.action === 'sort'
              ? 'badge-sort'
              : e.action === 'trash'
                ? 'badge-trash'
                : e.action === 'undo'
                  ? 'badge-undo'
                  : 'badge-skip';
        const actionLabel =
          e.action === 'copy'
            ? 'コピー'
            : e.action === 'sort'
              ? '移動'
              : e.action === 'trash'
                ? 'ごみ箱'
                : e.action === 'undo'
                  ? '元に戻す'
                  : 'スキップ';
        const destName = e.dest_path ? e.dest_path.split(/\\|\//).filter(Boolean).pop() || e.dest_path : '-';

        const tdTime = document.createElement('td');
        tdTime.textContent = e.timestamp.replace('T', ' ');

        const tdAction = document.createElement('td');
        const badgeSpan = document.createElement('span');
        badgeSpan.className = `log-action-badge ${badgeClass}`;
        badgeSpan.textContent = actionLabel;
        tdAction.appendChild(badgeSpan);

        const tdFile = document.createElement('td');
        tdFile.title = e.src_path || e.file_name;
        tdFile.textContent = e.file_name;

        const tdDest = document.createElement('td');
        tdDest.title = e.dest_path;
        tdDest.textContent = destName;

        tr.append(tdTime, tdAction, tdFile, tdDest);
        return tr;
      });
      this.logTableBody.replaceChildren(...rows);
    }
  }

  // --- Source, Sort, Filter & Drag-and-Drop Handlers ---
  private async handlePickSource() {
    const api = window.pywebview?.api;
    if (!api) return;
    const folder = await api.select_folder('仕分け元のフォルダを選択');
    if (folder) {
      this.config.source_dir = folder;
      this.sourcePathDisplay.textContent = folder;
      this.sourcePathDisplay.title = folder;
      const res = await api.load_source(folder, this.chkRecursive.checked);
      if (res.file_state) {
        this.renderFileState(res.file_state);
      }
      this.showToast(res.message || 'フォルダを読み込みました', 'success');
    }
  }

  private async handleDropOnSource() {
    const api = window.pywebview?.api;
    if (!api) return;
    const res = await api.consume_dropped_paths('source', -1);
    if (res.success) {
      if (res.source_dir) {
        this.config.source_dir = res.source_dir;
        this.sourcePathDisplay.textContent = res.source_dir;
        this.sourcePathDisplay.title = res.source_dir;
      }
      if (res.file_state) {
        this.renderFileState(res.file_state);
      }
      this.showToast(res.message || 'ドロップされたフォルダを読み込みました', 'success');
    } else if (res.message) {
      this.showToast(res.message, 'warning');
    }
  }

  private async handleDropOnSlot(slotIdx: number) {
    const api = window.pywebview?.api;
    if (!api) return;
    const res = await api.consume_dropped_paths('slot', slotIdx);
    if (res.success && res.destinations) {
      this.config.destinations = res.destinations;
      this.renderSlots();
      this.updatePresetDirtyState();
      this.showToast(res.message || '仕分け先スロットを設定しました', 'success');
    } else if (res.message) {
      this.showToast(res.message, 'warning');
    }
  }

  private async handleToggleRecursive() {
    const api = window.pywebview?.api;
    if (!api || !this.config.source_dir) return;
    const res = await api.toggle_recursive(this.chkRecursive.checked);
    this.config.recursive = this.chkRecursive.checked;
    if (res.file_state) {
      this.renderFileState(res.file_state);
    }
    this.showToast(res.message || '再帰モードを切り替えました', 'info');
  }

  private async handleSortOrFilterChange() {
    const api = window.pywebview?.api;
    if (!api) return;
    const sortBy = this.selSort.value;
    const filterType = this.selFilter.value;
    this.config.sort_by = sortBy;
    this.config.filter_type = filterType;
    const res = await api.set_sort_and_filter(sortBy, filterType);
    if (res.file_state) {
      this.renderFileState(res.file_state);
    }
    if (res.message) {
      this.setStatus(res.message);
    }
  }

  private async handleReload() {
    const api = window.pywebview?.api;
    if (!api || !this.config.source_dir) return;
    const res = await api.load_source(this.config.source_dir, this.chkRecursive.checked);
    if (res.file_state) {
      this.renderFileState(res.file_state);
    }
    this.showToast('再読み込み完了', 'info');
  }

  private async handleSortModeChange(mode: 'move' | 'copy') {
    this.applySortModeUI(mode);
    const api = window.pywebview?.api;
    if (!api) return;
    const res = await api.set_sort_mode(mode);
    if (res.success && res.message) {
      this.setStatus(res.message);
      this.showToast(res.message, 'info');
    }
  }

  private applySortModeUI(mode: 'move' | 'copy') {
    const isCopy = mode === 'copy';
    this.config.sort_mode = isCopy ? 'copy' : 'move';
    this.radioModeCopy.checked = isCopy;
    this.radioModeMove.checked = !isCopy;
    this.modeDescription.textContent = isCopy
      ? UI_STRINGS.SORT_MODE_COPY_DESC
      : UI_STRINGS.SORT_MODE_MOVE_DESC;
    this.guideSortAction.textContent = isCopy
      ? UI_STRINGS.GUIDE_SORT_COPY
      : UI_STRINGS.GUIDE_SORT_MOVE;

    // Fallback class for browsers without :has() support
    if (!CSS.supports('selector(:has(*))') && this.sidebarDestinations) {
      this.sidebarDestinations.classList.toggle('is-copy-mode', isCopy);
    }
  }

  // --- Preset Handlers (Manual Save) ---
  private async handleSelectPreset() {
    const api = window.pywebview?.api;
    if (!api) return;
    const presetId = this.selPreset.value;
    const res = await api.select_preset(presetId);
    if (res.success && res.destinations) {
      this.config.active_preset = res.active_preset || presetId;
      this.config.destinations = res.destinations;
      if (res.presets) this.config.presets = res.presets;
      this.renderPresets();
      this.renderSlots();
      this.setStatus(res.message || 'プリセットを切り替えました');
    }
  }

  private async handleOverwritePreset() {
    const api = window.pywebview?.api;
    if (!api) return;
    const activeId = this.config.active_preset || 'default';
    const currentName = this.config.presets?.[activeId]?.name || 'デフォルト';
    const res = await api.save_preset(activeId, currentName);
    if (res.success) {
      if (res.presets) this.config.presets = res.presets;
      if (res.active_preset) this.config.active_preset = res.active_preset;
      this.renderPresets();
      this.showToast(res.message || 'プリセットを上書き保存しました', 'success');
    }
  }

  private handleOpenNewPreset() {
    this.inputPresetName.value = '';
    this.presetDialog.returnValue = '';
    this.presetDialog.showModal();
    this.inputPresetName.focus();

    const onPresetClose = async () => {
      this.presetDialog.removeEventListener('close', onPresetClose);
      if (this.presetDialog.returnValue === 'confirm') {
        this.presetDialog.returnValue = '';
        const newName = this.inputPresetName.value.trim();
        if (!newName) {
          this.showToast('プリセット名を入力してください', 'warning');
          return;
        }
        const api = window.pywebview?.api;
        if (!api) return;
        const res = await api.save_preset('', newName);
        if (res.success) {
          if (res.presets) this.config.presets = res.presets;
          if (res.active_preset) this.config.active_preset = res.active_preset;
          this.renderPresets();
          this.showToast(res.message || '新規プリセットを保存しました', 'success');
        }
      }
    };
    this.presetDialog.addEventListener('close', onPresetClose);
  }

  private async handleDeletePreset() {
    const api = window.pywebview?.api;
    if (!api) return;
    const activeId = this.config.active_preset || 'default';
    if (activeId === 'default') return;
    const res = await api.delete_preset(activeId);
    if (res.success) {
      if (res.presets) this.config.presets = res.presets;
      this.config.active_preset = res.active_preset || 'default';
      if (res.destinations) this.config.destinations = res.destinations;
      this.renderPresets();
      this.renderSlots();
      this.showToast(res.message || 'プリセットを削除しました', 'info');
    }
  }

  private updatePresetDirtyState() {
    const activeId = this.config.active_preset || 'default';
    const savedDests = this.config.presets?.[activeId]?.destinations || [];
    const currDests = this.config.destinations;
    const isDirty =
      savedDests.length !== currDests.length ||
      currDests.some((d, i) => d !== savedDests[i]);

    if (isDirty) {
      this.btnPresetOverwrite.classList.add('unsaved');
      this.btnPresetOverwrite.textContent = '保存*';
    } else {
      this.btnPresetOverwrite.classList.remove('unsaved');
      this.btnPresetOverwrite.textContent = '保存';
    }
  }

  // --- File Operations (Sort, Trash, Undo, Skip, Rename, Explorer, External) ---
  private async handleSortToSlot(slotIdx: number) {
    const api = window.pywebview?.api;
    if (!api) return;

    const res = await api.sort_to(slotIdx);
    if (res.needs_dest) {
      this.showToast(res.message || '仕分け先が未設定です。設定してください', 'warning');
      const pickRes = await api.pick_and_set_slot(slotIdx);
      if (pickRes.success && pickRes.destinations) {
        this.config.destinations = pickRes.destinations;
        this.renderSlots();
        this.updatePresetDirtyState();
        this.showToast('フォルダを割り当てました。再度キーを押して仕分けてください', 'success');
      }
      return;
    }

    if (res.success && res.file_state) {
      this.renderFileState(res.file_state);
      this.setStatus(res.message || '仕分け完了');
    } else {
      this.showToast(res.message || '仕分けに失敗しました', 'danger');
    }
  }

  private async handleTrash() {
    const api = window.pywebview?.api;
    if (!api) return;
    const res = await api.trash_current();
    if (res.success && res.file_state) {
      this.renderFileState(res.file_state);
      this.setStatus(res.message || 'ごみ箱へ送りました');
      this.showToast(res.message || 'ごみ箱へ移動しました', 'warning');
    } else {
      this.showToast(res.message || '対象がありません', 'info');
    }
  }

  private handleOpenRename() {
    if (!this.fileState?.has_files || !this.fileState.file_info) return;
    const info = this.fileState.file_info;
    const ext = info.ext || '';
    const stem = info.stem ?? (ext && info.name.toLowerCase().endsWith(ext)
      ? info.name.slice(0, info.name.length - ext.length)
      : info.name);

    const isCopyMode = this.config.sort_mode === 'copy';
    this.renameCopyWarning.textContent = UI_STRINGS.RENAME_COPY_WARNING;
    this.renameCopyWarning.classList.toggle('hidden', !isCopyMode);
    this.btnRenameConfirm.textContent = isCopyMode ? '元ファイル名を変更する' : '変更する';

    this.inputRenameStem.value = stem;
    this.renameExtBadge.textContent = ext;
    this.renameDialog.returnValue = '';
    this.renameDialog.showModal();
    this.inputRenameStem.focus();
    this.inputRenameStem.select();

    const onRenameClose = async () => {
      this.renameDialog.removeEventListener('close', onRenameClose);
      if (this.renameDialog.returnValue === 'confirm') {
        this.renameDialog.returnValue = '';
        const newStem = this.inputRenameStem.value.trim();
        if (!newStem || newStem === stem) return;
        const api = window.pywebview?.api;
        if (!api) return;
        const res = await api.rename_current_file(newStem);
        if (res.success && res.file_state) {
          this.renderFileState(res.file_state);
          this.setStatus(res.message || '名前を変更しました');
          this.showToast(res.message || '名前を変更しました', 'success');
        } else if (res.message) {
          this.showToast(res.message, 'danger');
        }
      }
    };
    this.renameDialog.addEventListener('close', onRenameClose);
  }

  private async handleRevealExplorer() {
    if (!this.fileState?.has_files) return;
    const api = window.pywebview?.api;
    if (!api) return;
    const res = await api.reveal_in_explorer();
    if (res.message) {
      this.setStatus(res.message);
    }
  }

  private async handleOpenExternal() {
    if (!this.fileState?.has_files) return;
    const api = window.pywebview?.api;
    if (!api) return;
    const res = await api.open_external();
    if (res.message) {
      this.setStatus(res.message);
    }
  }

  private async handleUndo() {
    const api = window.pywebview?.api;
    if (!api) return;
    const res = await api.undo();
    if (res.success && res.file_state) {
      this.renderFileState(res.file_state);
      this.setStatus(res.message || '復元しました');
      this.showToast(res.message || '復元完了', 'success');
    } else {
      this.showToast(res.message || '取り消せる操作がありません', 'info');
    }
  }

  private async handleSkip() {
    const api = window.pywebview?.api;
    if (!api) return;
    const res = await api.skip_file();
    if (res.file_state) {
      this.renderFileState(res.file_state);
      this.setStatus(res.message || '');
    }
  }

  private async handleNextFile() {
    const api = window.pywebview?.api;
    if (!api) return;
    const res = await api.next_file();
    if (res.file_state) {
      this.renderFileState(res.file_state);
      if (res.message) this.setStatus(res.message);
    }
  }

  private async handlePrevFile() {
    const api = window.pywebview?.api;
    if (!api) return;
    const res = await api.prev_file();
    if (res.file_state) {
      this.renderFileState(res.file_state);
      if (res.message) this.setStatus(res.message);
    }
  }

  private async handleJumpTo(index: number) {
    const api = window.pywebview?.api;
    if (!api) return;
    const res = await api.jump_to(index);
    if (res.file_state) {
      this.renderFileState(res.file_state);
    }
  }

  private async changePage(delta: number) {
    const api = window.pywebview?.api;
    if (!api) return;
    const res = await api.change_page(delta);
    if (res.success && res.preview_url) {
      this.mainPreviewImg.src = res.preview_url;
      this.pageIndicator.textContent = `Page ${res.current_page} / ${res.total_pages}`;
    }
  }

  private async handleAddSlot() {
    const api = window.pywebview?.api;
    if (!api) return;
    const res = await api.add_slot();
    if (res.success && res.destinations) {
      this.config.destinations = res.destinations;
      this.renderSlots();
      this.updatePresetDirtyState();
    } else if (res.message) {
      this.showToast(res.message, 'warning');
    }
  }

  private async handlePickSlotDest(slotIdx: number) {
    const api = window.pywebview?.api;
    if (!api) return;
    const res = await api.pick_and_set_slot(slotIdx);
    if (res.success && res.destinations) {
      this.config.destinations = res.destinations;
      this.renderSlots();
      this.updatePresetDirtyState();
    }
  }

  private async handleRemoveSlot(slotIdx: number) {
    const api = window.pywebview?.api;
    if (!api) return;
    const res = await api.remove_slot(slotIdx);
    if (res.success && res.destinations) {
      this.config.destinations = res.destinations;
      this.renderSlots();
      this.updatePresetDirtyState();
    } else if (res.message) {
      this.showToast(res.message, 'warning');
    }
  }

  // --- Visual & UI Renders ---
  private renderConfig() {
    this.sourcePathDisplay.textContent = this.config.source_dir || '未選択';
    this.sourcePathDisplay.title = this.config.source_dir || '未選択';
    this.chkRecursive.checked = this.config.recursive;
    if (this.config.sort_by) this.selSort.value = this.config.sort_by;
    if (this.config.filter_type) this.selFilter.value = this.config.filter_type;
    this.applySortModeUI(this.config.sort_mode === 'copy' ? 'copy' : 'move');
    this.renderPresets();
    this.renderSlots();
  }

  private renderPresets() {
    const presets = this.config.presets || { default: { name: 'デフォルト', destinations: ['', '', '', ''] } };
    const activeId = this.config.active_preset || 'default';

    const options = Object.entries(presets).map(([id, item]) => {
      const opt = document.createElement('option');
      opt.value = id;
      opt.textContent = item.name;
      opt.selected = id === activeId;
      return opt;
    });
    this.selPreset.replaceChildren(...options);
    this.btnPresetDelete.disabled = activeId === 'default';
    this.updatePresetDirtyState();
  }

  private renderSlots() {
    const dests = this.config.destinations;
    const cards: HTMLElement[] = [];

    dests.forEach((path, idx) => {
      const keyLabel = idx < 9 ? `${idx + 1}` : (idx === 9 ? '0' : `${idx + 1}`);
      const folderName = path ? path.split(/\\|\//).filter(Boolean).pop() || path : '未設定 (クリック/ドロップで選択)';

      const card = document.createElement('div');
      card.className = 'slot-card';
      card.id = `slot-card-${idx}`;

      // Support folder drop directly onto slot card
      card.addEventListener('dragover', (e) => {
        e.preventDefault();
        e.stopPropagation();
        card.classList.add('drag-over');
      });
      card.addEventListener('dragleave', () => {
        card.classList.remove('drag-over');
      });
      card.addEventListener('drop', (e) => {
        e.preventDefault();
        e.stopPropagation();
        card.classList.remove('drag-over');
        this.handleDropOnSlot(idx);
      });

      const keyBtn = document.createElement('button');
      keyBtn.type = 'button';
      keyBtn.className = 'slot-key-btn';
      keyBtn.title = `ショートカットキー [${keyLabel}]`;
      keyBtn.textContent = keyLabel;
      keyBtn.addEventListener('click', () => {
        this.flashSlotButton(idx);
        this.handleSortToSlot(idx);
      });

      const infoDiv = document.createElement('div');
      infoDiv.className = 'slot-info';
      infoDiv.title = path || '仕分け先フォルダを選択';
      infoDiv.addEventListener('click', () => this.handlePickSlotDest(idx));

      const nameSpan = document.createElement('span');
      nameSpan.className = 'slot-name';
      nameSpan.textContent = folderName;

      const pathSpan = document.createElement('span');
      pathSpan.className = 'slot-path';
      pathSpan.textContent = path || 'フォルダ未設定';

      infoDiv.append(nameSpan, pathSpan);

      const actionsDiv = document.createElement('div');
      actionsDiv.className = 'slot-actions';

      const pickBtn = document.createElement('button');
      pickBtn.type = 'button';
      pickBtn.className = 'btn-slot-action';
      pickBtn.title = 'フォルダ変更';
      pickBtn.appendChild(createSvgIcon([
        'M11 4H4a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2v-7',
        'M18.5 2.5a2.121 2.121 0 0 1 3 3L12 15l-4 1 1-4 9.5-9.5z'
      ]));
      pickBtn.addEventListener('click', () => this.handlePickSlotDest(idx));
      actionsDiv.appendChild(pickBtn);

      if (dests.length > 4) {
        const removeBtn = document.createElement('button');
        removeBtn.type = 'button';
        removeBtn.className = 'btn-slot-action danger';
        removeBtn.title = 'スロット削除';
        removeBtn.appendChild(createSvgIcon([], [
          [18, 6, 6, 18],
          [6, 6, 18, 18]
        ]));
        removeBtn.addEventListener('click', (e) => {
          e.stopPropagation();
          this.handleRemoveSlot(idx);
        });
        actionsDiv.appendChild(removeBtn);
      }

      card.append(keyBtn, infoDiv, actionsDiv);
      cards.push(card);
    });

    this.slotsList.replaceChildren(...cards);
    this.btnAddSlot.style.display = dests.length >= 10 ? 'none' : 'inline-flex';
  }

  private flashSlotButton(slotIdx: number) {
    const card = document.getElementById(`slot-card-${slotIdx}`);
    if (card) {
      card.classList.remove('flash-active');
      void card.offsetWidth;
      card.classList.add('flash-active');
      setTimeout(() => card.classList.remove('flash-active'), 250);
    }
  }

  private renderFileState(state: FileState) {
    this.fileState = state;
    this.renderSessionId++;
    const currentSession = this.renderSessionId;

    this.btnUndo.disabled = !state.can_undo;
    this.resetZoom();

    if (!this.fileState.has_files) {
      this.countCurrent.textContent = '0';
      this.countTotal.textContent = '0';
      this.fileNameDisplay.textContent = UI_STRINGS.NO_DATA_AVAILABLE;
      this.fileMetaDisplay.textContent = '';
      this.mainPreviewImg.classList.add('hidden');
      this.previewPlaceholder.classList.remove('hidden');
      this.previewPlaceholderText.textContent = UI_STRINGS.NO_DATA_AVAILABLE;
      this.previewErrorDetail.classList.add('hidden');
      this.pageControls.classList.add('hidden');
      this.thumbnailStrip.replaceChildren();
      return;
    }

    // Counters
    this.countCurrent.textContent = String(state.current_index);
    this.countTotal.textContent = String(state.total_files);

    // File info
    if (state.file_info) {
      this.fileNameDisplay.textContent = state.file_info.name;
      this.fileNameDisplay.title = state.file_info.path;
      this.fileMetaDisplay.textContent = `${state.file_info.ext.toUpperCase()} | ${state.file_info.size}`;
    }

    // Multi-page controls
    if (state.total_pages > 1) {
      this.pageControls.classList.remove('hidden');
      this.pageIndicator.textContent = `Page ${state.current_page} / ${state.total_pages}`;
    } else {
      this.pageControls.classList.add('hidden');
    }

    // Preview Image or Diagnostic Error or Async Fetch
    if (state.preview_url) {
      this.mainPreviewImg.src = state.preview_url;
      this.mainPreviewImg.classList.remove('hidden');
      this.previewPlaceholder.classList.add('hidden');
      this.previewErrorDetail.classList.add('hidden');
    } else if (state.preview_error) {
      this.showPreviewDiagnosticError(state.preview_error);
    } else {
      // Cache miss on fast switch -> fetch main preview asynchronously without blocking keys
      this.mainPreviewImg.classList.add('hidden');
      this.previewPlaceholder.classList.remove('hidden');
      this.previewPlaceholderText.textContent = 'プレビューを読み込み中...';
      this.previewErrorDetail.classList.add('hidden');
      void this.loadPreviewAsync(currentSession);
    }

    // Render thumbnail strip immediately & stream missing thumbnails in background chunks
    this.renderThumbnailStrip(state.thumbnails, currentSession);
  }

  private showPreviewDiagnosticError(reason: string) {
    this.mainPreviewImg.classList.add('hidden');
    this.previewPlaceholder.classList.remove('hidden');
    this.previewPlaceholderText.textContent = UI_STRINGS.UNSUPPORTED_PREVIEW;
    this.previewErrorDetail.textContent = `原因: ${reason}`;
    this.previewErrorDetail.classList.remove('hidden');
  }

  private async loadPreviewAsync(sessionId: number) {
    const api = window.pywebview?.api;
    if (!api) return;
    try {
      const res = await api.fetch_current_preview();
      if (sessionId !== this.renderSessionId) return; // Stale request cancelled!

      if (res.preview_url) {
        this.mainPreviewImg.src = res.preview_url;
        this.mainPreviewImg.classList.remove('hidden');
        this.previewPlaceholder.classList.add('hidden');
        this.previewErrorDetail.classList.add('hidden');
      } else if (res.preview_error) {
        this.showPreviewDiagnosticError(res.preview_error);
      }

      if (res.total_pages && res.total_pages > 1) {
        this.pageControls.classList.remove('hidden');
        this.pageIndicator.textContent = `Page ${res.current_page || 1} / ${res.total_pages}`;
      }
    } catch (err) {
      if (sessionId === this.renderSessionId) {
        this.showPreviewDiagnosticError(`読み込みエラー: ${err}`);
      }
    }
  }

  private renderThumbnailStrip(thumbnails: ThumbnailItem[], sessionId: number) {
    const isReducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    let currentElement: HTMLElement | null = null;
    const missingIndices: number[] = [];
    const currentIdx0 = (this.fileState?.current_index ?? 1) - 1;
    const thumbImgMap = new Map<number, { btn: HTMLButtonElement; img: HTMLImageElement }>();

    const items = thumbnails.map((item) => {
      const btn = document.createElement('button');
      btn.type = 'button';
      btn.className = `thumb-item ${item.is_current ? 'active' : ''} ${item.thumb_url ? '' : 'thumb-loading'}`.trim();
      if (item.is_current) {
        btn.setAttribute('aria-current', 'true');
        currentElement = btn;
      }
      btn.title = item.name;

      const img = document.createElement('img');
      img.className = 'thumb-img';
      if (item.thumb_url) {
        img.src = item.thumb_url;
      } else {
        img.classList.add('hidden');
        missingIndices.push(item.index);
      }
      img.alt = item.name;

      const nameSpan = document.createElement('span');
      nameSpan.className = 'thumb-name';
      nameSpan.textContent = item.name;

      btn.append(img, nameSpan);
      btn.addEventListener('click', () => this.handleJumpTo(item.index));
      thumbImgMap.set(item.index, { btn, img });
      return btn;
    });

    this.thumbnailStrip.replaceChildren(...items);

    if (currentElement) {
      (currentElement as HTMLElement).scrollIntoView({
        behavior: isReducedMotion ? 'instant' : 'smooth',
        inline: 'center',
        block: 'nearest'
      });
    }

    if (missingIndices.length > 0) {
      // Sort missing thumbnails from closest to current file outward
      missingIndices.sort((a, b) => Math.abs(a - currentIdx0) - Math.abs(b - currentIdx0));
      void this.loadMissingThumbnailsAsync(sessionId, missingIndices, thumbImgMap);
    }
  }

  private async loadMissingThumbnailsAsync(
    sessionId: number,
    missingIndices: number[],
    thumbImgMap: Map<number, { btn: HTMLButtonElement; img: HTMLImageElement }>
  ) {
    const api = window.pywebview?.api;
    if (!api) return;

    const chunkSize = 3;
    for (let i = 0; i < missingIndices.length; i += chunkSize) {
      if (sessionId !== this.renderSessionId) return; // Cancel immediately on navigation!
      const chunk = missingIndices.slice(i, i + chunkSize);
      try {
        const res = await api.fetch_thumbnails_chunk(chunk);
        if (sessionId !== this.renderSessionId) return;
        if (res.thumbnails) {
          for (const [idxStr, dataUrl] of Object.entries(res.thumbnails)) {
            const idx = Number(idxStr);
            const entry = thumbImgMap.get(idx);
            if (entry) {
              entry.btn.classList.remove('thumb-loading');
              if (dataUrl) {
                entry.img.src = dataUrl;
                entry.img.classList.remove('hidden');
              }
            }
          }
        }
      } catch {
        // Ignore transient chunk error if cancelled
      }
    }
  }

  private setStatus(msg: string) {
    this.statusBarMessage.textContent = msg;
  }

  private showToast(msg: string, type: 'success' | 'warning' | 'danger' | 'info' = 'info') {
    const toast = document.createElement('div');
    toast.className = `toast ${type}`;

    const msgSpan = document.createElement('span');
    msgSpan.className = 'toast-message';
    msgSpan.textContent = msg;

    const closeBtn = document.createElement('button');
    closeBtn.type = 'button';
    closeBtn.className = 'toast-close-btn';
    closeBtn.title = '閉じる';
    closeBtn.setAttribute('aria-label', '通知を閉じる');
    closeBtn.textContent = '×';

    toast.append(msgSpan, closeBtn);
    this.toastContainer.appendChild(toast);

    let removeTimer: number | null = null;
    const startDismissTimer = () => {
      removeTimer = window.setTimeout(() => {
        dismiss();
      }, 3000);
    };

    const stopDismissTimer = () => {
      if (removeTimer !== null) {
        clearTimeout(removeTimer);
        removeTimer = null;
      }
    };

    const dismiss = () => {
      stopDismissTimer();
      toast.style.opacity = '0';
      toast.style.transition = 'opacity 0.25s ease';
      setTimeout(() => toast.remove(), 250);
    };

    closeBtn.addEventListener('click', dismiss);
    toast.addEventListener('mouseenter', stopDismissTimer);
    toast.addEventListener('mouseleave', startDismissTimer);
    toast.addEventListener('focusin', stopDismissTimer);
    toast.addEventListener('focusout', startDismissTimer);

    startDismissTimer();
  }
}

document.addEventListener('DOMContentLoaded', () => {
  const app = new DataSorterApp();
  app.init();
});
