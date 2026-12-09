<template>
  <section class="page" :data-module="meta.key">
    <header class="page-head">
      <div>
        <h2>{{ meta.name }}</h2>
        <p class="page-desc">{{ meta.desc }}</p>
      </div>
      <div class="page-actions">
        <button class="btn primary" data-testid="open-create" type="button" @click="openCreate">
          登记{{ meta.entity }}
        </button>
        <button class="btn" data-testid="export" type="button" @click="exportRows">
          导出{{ meta.name }}清单
        </button>
      </div>
    </header>

    <div v-if="notice" class="notice-bar" data-testid="action-notice">
      <span>{{ notice }}</span>
      <button class="notice-close" type="button" aria-label="关闭提示" @click="notice = ''">×</button>
    </div>

    <div class="stat-row">
      <article v-for="item in stats" :key="item.label" class="stat-card">
        <span class="stat-label">{{ item.label }}</span>
        <strong class="stat-value">{{ item.value }}</strong>
      </article>
    </div>

    <p class="status-legend">
      <span v-for="item in statusSummary" :key="item.status" class="legend-item">
        {{ item.status }}：{{ item.count }}
      </span>
    </p>

    <form class="filter-bar" @submit.prevent="reload">
      <label v-for="field in filterFields" :key="field" class="filter-item">
        <span>{{ field }}</span>
        <input v-model="filters[field]" :data-testid="`filter-${field}`" :placeholder="`按${field}检索`" />
      </label>
      <button class="btn" data-testid="query" type="submit">查询</button>
      <button class="btn ghost" data-testid="reset" type="button" @click="resetFilters">重置条件</button>
    </form>

    <!-- 跨模块联动面板：按模块显示关联业务信息 -->
    <div v-if="crossModuleInfo.show" class="cross-module-panel">
      <h4>{{ crossModuleInfo.title }}</h4>
      <ul class="cross-module-list">
        <li v-for="item in crossModuleInfo.items" :key="item.key" class="cross-module-item">
          <span class="cm-label">{{ item.label }}：</span>
          <span :class="{ 'cm-warn': item.warning }">{{ item.value }}</span>
        </li>
      </ul>
    </div>

    <!-- 技艺建档 ↔ 数字化采集 归档关联核对面板 -->
    <div v-if="showLinkPanel" class="link-panel" data-testid="archive-link-panel">
      <h4>归档关联核对：原建档编号（AR）↔ 采集原编号（G）</h4>
      <p class="panel-hint">
        每笔归档只回写本次显式所选采集单的存储位置；未完成内容核对的资料不会进入已归档位置。
      </p>
      <div v-if="borrowableItems.length" class="borrow-chips" data-testid="borrowable-materials">
        <span class="borrow-title">借阅可取得资料：</span>
        <span
          v-for="item in borrowableItems"
          :key="`${item.archive_no}-${item.collection_no}`"
          class="borrow-chip"
          :class="{ 'is-available': item.borrowable, 'is-loaned': item.archive_status === '已借出' }"
          :data-testid="`borrowable-${item.collection_no}`"
          :data-borrowable="item.borrowable ? 'yes' : 'no'"
        >
          {{ item.archive_no }} → {{ item.collection_no }} {{ item.material_type }}｜{{ item.loan_state }}
        </span>
      </div>
      <div class="table-scroll">
        <table class="data-table link-table">
          <thead>
            <tr>
              <th>原建档编号</th>
              <th>建档技艺</th>
              <th>采集原编号</th>
              <th>采集对象</th>
              <th>资料核对</th>
              <th>数字化采集工作台·存储位置</th>
              <th>关联登记时间</th>
            </tr>
          </thead>
          <tbody>
            <tr
              v-for="link in archiveLinks"
              :key="link.id"
              :data-testid="`link-row-${link.collection_no}`"
              :data-archive-no="link.archive_no"
              :data-collection-no="link.collection_no"
            >
              <td class="code-cell strong">{{ link.archive_no }}</td>
              <td>{{ link.archive_name }}</td>
              <td class="code-cell strong">{{ link.collection_no }}</td>
              <td>{{ link.collection_name }}</td>
              <td>
                <span class="badge" :class="link.verify_state === '已核准' ? 'badge-ok' : 'badge-warn'">
                  {{ link.verify_state }}
                </span>
              </td>
              <td class="location-cell">{{ digitById.get(link.collection_id)?.['存储位置'] ?? '—' }}</td>
              <td class="nowrap">{{ link.created_at }}</td>
            </tr>
            <tr v-if="!archiveLinks.length">
              <td colspan="7" class="empty-state">
                尚无归档关联。在「技艺建档」点击某条记录的「审核归档」，在核对弹窗中选择对应的采集单后，
                本面板与数字化采集工作台的存储位置、原建档编号将同步一致。
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>

    <div class="table-scroll">
      <table class="data-table">
        <thead>
          <tr>
            <th v-for="column in meta.fields" :key="column">{{ column }}</th>
            <th>当前状态</th>
            <th>可执行动作</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="row in rows" :key="String(row.id)" :data-testid="`row-${row.id}`" :data-status="String(row.status)">
            <td v-for="column in meta.fields" :key="column">{{ row[column] ?? '—' }}</td>
            <td>{{ row.status }}</td>
            <td class="row-actions">
              <button
                v-for="action in meta.actions"
                :key="action"
                class="link"
                type="button"
                :data-testid="`action-${row.id}-${action}`"
                :disabled="actingKey === `${row.id}:${action}`"
                @click="onAction(action, row)"
              >
                {{ action }}
              </button>
            </td>
          </tr>
          <tr v-if="!rows.length">
            <td :colspan="meta.fields.length + 2" class="empty-state">
              暂无{{ meta.name }}数据，可先登记{{ meta.entity }}
            </td>
          </tr>
        </tbody>
      </table>
    </div>

    <div v-if="showCreate" class="modal-backdrop" data-testid="create-modal">
      <form class="modal" @submit.prevent="submitCreate">
        <h3>登记{{ meta.entity }}</h3>
        <label v-for="field in createFieldList" :key="field" class="create-field">
          <span>{{ field }}</span>
          <input v-model="createValues[field]" :data-testid="`create-${field}`" required />
        </label>
        <div class="page-actions">
          <button class="btn" type="button" @click="showCreate = false">取消</button>
          <button class="btn primary" data-testid="submit-create" type="submit" :disabled="creating">
            {{ creating ? '提交中…' : '确认登记' }}
          </button>
        </div>
      </form>
    </div>

    <!-- 技艺建档归档核对弹窗：显式选择本笔归档对应的采集单 -->
    <div
      v-if="archiveModal.open"
      class="modal-backdrop"
      data-testid="archive-modal"
      @click.self="closeArchiveDialog"
    >
      <div class="modal archive-modal" role="dialog" aria-label="技艺建档归档核对">
        <h3>归档核对 · {{ archiveModal.row?.['建档编号'] }} {{ archiveModal.row?.['技艺名称'] }}</h3>
        <p class="modal-hint">
          归档的实际核对结果将写入数字化采集工作台。请按采集原编号（G-xx）选择<b>本笔归档对应的那一张采集单</b>；
          同前缀、名称仅末尾多“续页”的其它采集单不会被改动。
        </p>
        <div class="archive-meta">
          <span>原建档号：<b class="code-cell" data-testid="archive-modal-no">{{ archiveModal.row?.['建档编号'] ?? '—' }}</b></span>
          <span>所属项目：{{ archiveModal.row?.['所属项目'] ?? '—' }}</span>
          <span>档案状态：{{ archiveModal.row?.['档案状态'] ?? '—' }}</span>
        </div>
        <div class="collect-list" data-testid="archive-collection-list">
          <label
            v-for="candidate in archiveCandidates"
            :key="String(candidate.id)"
            class="collect-option"
            :class="{
              'is-selected': archiveModal.selectedCode === collectionCode(candidate),
              'is-pending': !collectionVerified(candidate),
            }"
            :data-testid="`archive-collection-option`"
            :data-code="collectionCode(candidate)"
            :data-verified="collectionVerified(candidate) ? 'yes' : 'no'"
          >
            <input
              v-model="archiveModal.selectedCode"
              type="radio"
              name="archive-collection"
              :value="collectionCode(candidate)"
            />
            <div class="collect-body">
              <div class="collect-head">
                <span class="code-tag">{{ collectionCode(candidate) }}</span>
                <span class="collect-name">{{ candidate['采集对象'] ?? '—' }}</span>
                <span
                  class="badge"
                  :class="collectionVerified(candidate) ? 'badge-ok' : 'badge-warn'"
                  data-testid="collection-verify-badge"
                >
                  {{ candidate['资料核对'] || '待整理' }}
                </span>
              </div>
              <div class="collect-sub">
                {{ candidate['数据类型'] ?? '—' }}｜当前存储位置：{{ candidate['存储位置'] || '—' }}
                <template v-if="candidate['原建档编号']">｜已关联原建档号 {{ candidate['原建档编号'] }}</template>
              </div>
              <div v-if="!collectionVerified(candidate)" class="collect-warn">
                该资料尚未完成实际内容核对，确认归档会被拦截；可先归档已核准采集，或在数字化采集完成「完成内容核对」后再办理。
              </div>
            </div>
          </label>
          <p v-if="!archiveCandidates.length" class="empty-state">数字化采集台暂无采集单，请先在数字化采集模块登记。</p>
        </div>
        <p v-if="archiveModal.error" class="error-text modal-error" data-testid="archive-modal-error">
          {{ archiveModal.error }}
        </p>
        <div class="page-actions">
          <button class="btn" data-testid="cancel-archive" type="button" @click="closeArchiveDialog">取消</button>
          <button
            class="btn primary"
            data-testid="confirm-archive"
            type="button"
            :disabled="!archiveModal.selectedCode"
            @click="confirmArchive"
          >
            确认归档并写入采集台
          </button>
        </div>
      </div>
    </div>

    <footer class="page-foot">
      <span>共 {{ total }} 条{{ meta.name }}记录</span>
      <span v-if="errorMessage" class="error-text" data-testid="page-error">{{ errorMessage }}</span>
    </footer>
  </section>
</template>

<script setup lang="ts">
import { computed, nextTick, onMounted, ref, watch } from 'vue'

import {
  createEntry,
  downloadEntries,
  listArchiveLinks,
  listBorrowableMaterials,
  listEntries,
  moduleMeta,
  runAction as applyAction,
} from '@/api/backend-service'
import type { ActionPayloadInput } from '@/api/backend-service'
import type { ArchiveLink, BorrowableMaterial, EntryRow } from '@/data/types'

const props = defineProps<{ moduleKey: string }>()
const meta = moduleMeta(props.moduleKey)
const rows = ref<EntryRow[]>([])
const total = ref(0)
const errorMessage = ref('')
const notice = ref('')
const filters = ref<Record<string, string>>({})
const filterFields = meta.fields.slice(0, 3)
const createFieldList = computed(() => meta.createFields ?? meta.fields)
const showCreate = ref(false)
const creating = ref(false)
const createValues = ref<Record<string, string>>({})
const actingKey = ref('')
let noticeTimer: ReturnType<typeof setTimeout> | undefined

const isArchiveModule = computed(() => props.moduleKey === 'skill_archive')
const showLinkPanel = computed(
  () => props.moduleKey === 'skill_archive' || props.moduleKey === 'digitization',
)

// 归档关联核对面板数据
const archiveLinks = ref<ArchiveLink[]>([])
const borrowableItems = ref<BorrowableMaterial[]>([])
const digitRows = ref<EntryRow[]>([])
const digitById = computed(() => {
  const map = new Map<number, EntryRow>()
  for (const row of digitRows.value) map.set(Number(row.id), row)
  return map
})

// 归档核对弹窗状态
const archiveModal = ref<{
  open: boolean
  row: EntryRow | null
  selectedCode: string
  error: string
}>({ open: false, row: null, selectedCode: '', error: '' })

const archiveCandidates = computed<EntryRow[]>(() =>
  [...digitRows.value].sort((a, b) =>
    collectionCode(a).localeCompare(collectionCode(b), 'zh-Hans-CN', { numeric: true }),
  ),
)

const stats = computed(() => [
  { label: meta.metrics[0], value: total.value },
  { label: meta.metrics[1], value: rows.value.filter((row) => row.status === meta.statuses[1]).length },
  {
    label: meta.metrics[2],
    value: rows.value.filter((row) => row.status === meta.statuses[meta.statuses.length - 1]).length,
  },
])
const statusSummary = computed(() =>
  meta.statuses.map((status) => ({
    status,
    count: rows.value.filter((row) => String(row.status) === status).length,
  })),
)

function collectionCode(row: EntryRow): string {
  return String(row['采集编号'] ?? '') || `G-${row.id}`
}

function archiveCode(row: EntryRow): string {
  return String(row['建档编号'] ?? '') || `AR-${row.id}`
}

function collectionVerified(row: EntryRow): boolean {
  return String(row['资料核对'] ?? '') === '已核准'
}

function showNotice(message: string) {
  notice.value = message
  if (noticeTimer) clearTimeout(noticeTimer)
  noticeTimer = setTimeout(() => {
    notice.value = ''
  }, 10000)
}

// 跨模块联动数据（评估 / 展演面板沿用）
const crossInheritorRows = ref<EntryRow[]>([])
const crossMediaRows = ref<EntryRow[]>([])

const crossModuleInfo = computed(() => {
  // 评估模块：显示关联传承人审批状态
  if (props.moduleKey === 'evaluation') {
    const inheritors = crossInheritorRows.value
    const items = inheritors.length > 0
      ? inheritors.map((r: EntryRow) => ({
          key: String(r.id),
          label: `${r['姓名'] || '—'}（${r['传承项目'] || '—'}）`,
          value: `${r.status || '—'} | ${r['传承状态'] || '—'}`,
          warning: String(r.status || '').includes('待审核') || String(r.status || '').includes('草稿'),
        }))
      : [{ key: 'none', label: '关联传承人', value: '暂无数据', warning: false }]
    return { show: true, title: '关联传承人审批状态', items }
  }

  // 展演模块：显示关联媒体报道统计
  if (props.moduleKey === 'exhibition') {
    const media = crossMediaRows.value
    const totalCount = media.length
    const published = media.filter((r: EntryRow) => String(r.status) === '已收录').length
    const pending = media.filter((r: EntryRow) => String(r.status) === '待审核').length
    return {
      show: true,
      title: '关联媒体报道统计',
      items: [
        { key: 'total', label: '报道总数', value: String(totalCount), warning: false },
        { key: 'published', label: '已收录', value: String(published), warning: false },
        { key: 'pending', label: '待审核', value: String(pending), warning: pending > 0 },
      ],
    }
  }

  return { show: false, title: '', items: [] }
})

async function loadLinkData() {
  if (!showLinkPanel.value) {
    archiveLinks.value = []
    borrowableItems.value = []
    digitRows.value = []
    return
  }
  try {
    const [linksResult, borrowResult, digitResult] = await Promise.all([
      listArchiveLinks(),
      listBorrowableMaterials(false),
      listEntries('digitization', { size: '200' }),
    ])
    archiveLinks.value = linksResult.items
    borrowableItems.value = borrowResult.items
    digitRows.value = digitResult.items
  } catch {
    // 关联面板是对账辅助信息，读取失败不阻断主列表
  }
}

// 监听模块切换，加载跨模块数据
watch(
  () => props.moduleKey,
  async (newKey: string) => {
    crossInheritorRows.value = []
    crossMediaRows.value = []
    archiveModal.value = { open: false, row: null, selectedCode: '', error: '' }
    notice.value = ''
    if (newKey === 'evaluation') {
      try {
        const result = await listEntries('inheritor', {})
        crossInheritorRows.value = result.items
      } catch { /* 静默失败 */ }
    } else if (newKey === 'exhibition') {
      try {
        const result = await listEntries('media_coverage', {})
        crossMediaRows.value = result.items
      } catch { /* 静默失败 */ }
    }
    await loadLinkData()
  },
  { immediate: true },
)

function resetFilters() {
  filters.value = {}
  void reload()
}

async function exportRows() {
  errorMessage.value = ''
  try {
    await downloadEntries(meta.key, filters.value)
  } catch (error) {
    errorMessage.value = error instanceof Error ? error.message : '导出失败'
  }
}

function openCreate() {
  createValues.value = Object.fromEntries(createFieldList.value.map((field) => [field, '']))
  errorMessage.value = ''
  showCreate.value = true
}

async function submitCreate() {
  creating.value = true
  errorMessage.value = ''
  try {
    const result = await createEntry(meta.key, createValues.value)
    if (!result.ok) throw new Error(result.message)
    showCreate.value = false
    await reload()
    if (showLinkPanel.value) await loadLinkData()
  } catch (error) {
    errorMessage.value = error instanceof Error ? error.message : '登记失败'
  } finally {
    creating.value = false
  }
}

async function runGenericAction(action: string, row: EntryRow, payload: ActionPayloadInput = {}) {
  errorMessage.value = ''
  actingKey.value = `${row.id}:${action}`
  try {
    const result = await applyAction(meta.key, Number(row.id), action, payload)
    if (!result.ok) throw new Error(result.message)
    const flowMessage = result.cross_flows?.find((flow) => flow?.ok && flow.message)?.message
    showNotice(String(flowMessage || result.message))
    await reload()
    if (showLinkPanel.value) await loadLinkData()
  } catch (error) {
    errorMessage.value = error instanceof Error ? error.message : '操作失败'
  } finally {
    actingKey.value = ''
  }
}

function onAction(action: string, row: EntryRow) {
  // 技艺建档的「审核归档」必须先做归档核对、显式选择采集单
  if (isArchiveModule.value && action === '审核归档') {
    void openArchiveDialog(row)
    return
  }
  void runGenericAction(action, row)
}

async function openArchiveDialog(row: EntryRow) {
  errorMessage.value = ''
  archiveModal.value = { open: true, row, selectedCode: '', error: '' }
  if (!digitRows.value.length) await loadLinkData()

  const planned = String(row['关联采集编号'] ?? '')
    .split(/[,，、;；\s]+/)
    .map((token) => token.trim())
    .filter(Boolean)
  const candidates = archiveCandidates.value
  const thisArchiveNo = archiveCode(row)
  const ownerOf = (candidate: EntryRow) => String(candidate['原建档编号'] ?? '').trim()

  const plannedCandidates = planned
    .map((code) => candidates.find((candidate) => collectionCode(candidate) === code))
    .filter((candidate): candidate is EntryRow => Boolean(candidate))

  // 默认选择顺序：计划内已核准且尚未关联 → 计划内已属本档（重试）→ 任意已核准未关联
  const unlinkedVerified = plannedCandidates.find(
    (candidate) => collectionVerified(candidate) && !ownerOf(candidate),
  )
  const ownedByThis = plannedCandidates.find(
    (candidate) => collectionVerified(candidate) && ownerOf(candidate) === thisArchiveNo,
  )
  const anyUnlinkedVerified = candidates.find(
    (candidate) => collectionVerified(candidate) && !ownerOf(candidate),
  )
  const chosen = unlinkedVerified ?? ownedByThis ?? anyUnlinkedVerified
  if (chosen) archiveModal.value.selectedCode = collectionCode(chosen)
  // 候选单较多时，把默认选中的那张（本档计划/重试对象）滚动到弹窗可视区
  await nextTick()
  const selectedCode = archiveModal.value.selectedCode
  if (selectedCode) {
    const optionEl = document.querySelector<HTMLElement>(
      `[data-testid="archive-modal"] [data-testid="archive-collection-option"][data-code="${selectedCode}"]`,
    )
    optionEl?.scrollIntoView({ block: 'center' })
  }
}

function closeArchiveDialog() {
  archiveModal.value = { open: false, row: null, selectedCode: '', error: '' }
}

async function confirmArchive() {
  const modalRow = archiveModal.value.row
  const code = archiveModal.value.selectedCode
  if (!modalRow || !code) {
    archiveModal.value.error = '请选择本次归档对应的数字化采集单（采集编号）'
    return
  }
  const target = archiveCandidates.value.find((candidate) => collectionCode(candidate) === code)
  const payload: ActionPayloadInput = {
    collection_no: code,
    collection_id: target ? Number(target.id) : undefined,
    archive_no: archiveCode(modalRow),
  }

  // 先关闭核对弹窗：慢答复（如人为延迟 700ms / 首答复丢失重试）不得挡住另一笔并发办理。
  archiveModal.value = { open: false, row: null, selectedCode: '', error: '' }
  errorMessage.value = ''
  actingKey.value = `${modalRow.id}:审核归档`
  try {
    const result = await applyAction(meta.key, Number(modalRow.id), '审核归档', payload)
    if (!result.ok) {
      errorMessage.value = result.message
      return
    }
    const flow = result.cross_flows?.find((item) => item && typeof item.ok === 'boolean')
    showNotice(String(flow?.message || result.message || '归档核对完成'))
    await reload()
    await loadLinkData()
  } catch (error) {
    errorMessage.value = error instanceof Error ? error.message : '归档请求失败'
  } finally {
    actingKey.value = ''
  }
}

async function reload() {
  errorMessage.value = ''
  try {
    const payload = await listEntries(meta.key, filters.value)
    rows.value = payload.items
    total.value = payload.total
  } catch (error) {
    errorMessage.value = error instanceof Error ? error.message : '业务列表读取失败'
  }
}

onMounted(reload)
</script>
