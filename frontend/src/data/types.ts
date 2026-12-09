/** 纯前端数据层的公共类型：与全栈版后端返回的结构保持一致，换回后端时页面不用改。 */

export type EntryRow = {
  id: number
  status: string
  pending: boolean
  abnormal: boolean
  [field: string]: string | number | boolean | null | undefined
}

export type ModuleMeta = {
  key: string
  name: string
  entity: string
  desc: string
  fields: string[]
  /** 登记弹窗实际填写的字段；缺省时与 fields 一致（系统回写字段可不进表单） */
  createFields?: string[]
  statuses: string[]
  actions: string[]
  actionTargets: Record<string, string>
  metrics: string[]
}

export type PageResult = {
  items: EntryRow[]
  total: number
  page: number
  size: number
}

export type CrossFlowResult = {
  ok?: boolean
  message?: string
  affected_entity?: string
  affected_ids?: number[]
  archive_no?: string
  collection_codes?: string[]
  created_links?: number
  reused_links?: number
  [key: string]: unknown
}

export type ActionResult = {
  ok: boolean
  message: string
  entry?: EntryRow | null
  cross_flows?: CrossFlowResult[]
}

export type ArchiveLink = {
  id: number
  archive_id: number
  archive_no: string
  archive_name: string
  collection_id: number
  collection_no: string
  collection_name: string
  material_type: string
  verify_state: string
  phase: string
  request_key: string
  created_at: string
  updated_at: string
}

export type BorrowableMaterial = {
  archive_no: string
  archive_name: string
  archive_status: string
  collection_no: string
  collection_name: string
  material_type: string
  verify_state: string
  storage_location: string
  borrowable: boolean
  loan_state: string
}

export type OverviewResult = {
  cards: { label: string; value: number }[]
  modules: { name: string; created: number; pending: number; abnormal: number }[]
}
