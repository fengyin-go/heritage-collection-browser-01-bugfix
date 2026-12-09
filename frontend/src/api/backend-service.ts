import { request } from './client'
import { moduleMeta } from '@/data/modules'
import type {
  ActionResult,
  ArchiveLink,
  BorrowableMaterial,
  EntryRow,
  OverviewResult,
  PageResult,
} from '@/data/types'

export { moduleMeta }

export async function listEntries(
  key: string,
  filters: Record<string, string> = {},
): Promise<PageResult> {
  const query = new URLSearchParams(filters).toString()
  const response = await request(`/api/${key}?${query}`)
  if (!response.ok) throw new Error('业务数据读取失败')
  return await response.json()
}

export async function createEntry(
  key: string,
  values: Record<string, string>,
): Promise<ActionResult> {
  const response = await request(`/api/${key}`, {
    method: 'POST',
    body: JSON.stringify({ values }),
  })
  return await response.json()
}

export type ActionPayloadInput = {
  /** 技艺建档归档核对时显式选择的采集单 */
  collection_id?: number
  collection_no?: string
  collection_ids?: number[]
  collection_codes?: string[]
  archive_no?: string
  mode?: string
  request_key?: string
  remark?: string
}

export async function runAction(
  key: string,
  id: number,
  action: string,
  payload: ActionPayloadInput = {},
): Promise<ActionResult> {
  const response = await request(`/api/${key}/${id}/actions`, {
    method: 'POST',
    body: JSON.stringify({ action, ...payload }),
  })
  return await response.json()
}

export async function listArchiveLinks(
  params: Record<string, string> = {},
): Promise<{ items: ArchiveLink[]; total: number }> {
  const query = new URLSearchParams(params).toString()
  const response = await request(`/api/archive-links${query ? `?${query}` : ''}`)
  if (!response.ok) throw new Error('归档关联读取失败')
  return await response.json()
}

export async function listBorrowableMaterials(
  onlyAvailable = false,
): Promise<{ items: BorrowableMaterial[]; total: number }> {
  const query = onlyAvailable ? '?only_available=true' : ''
  const response = await request(`/api/archive-links/borrowable${query}`)
  if (!response.ok) throw new Error('可借资料读取失败')
  return await response.json()
}

export async function downloadEntries(
  key: string,
  filters: Record<string, string> = {},
): Promise<void> {
  const query = new URLSearchParams(filters).toString()
  const response = await request(`/api/${key}/export?${query}`)
  if (!response.ok) throw new Error('业务数据导出失败')
  const url = URL.createObjectURL(await response.blob())
  const anchor = document.createElement('a')
  anchor.href = url
  anchor.download = `${key}.csv`
  document.body.appendChild(anchor)
  anchor.click()
  document.body.removeChild(anchor)
  URL.revokeObjectURL(url)
}

export async function loadOverview(): Promise<OverviewResult> {
  const response = await request('/api/overview')
  if (!response.ok) throw new Error('运营概览读取失败')
  return await response.json()
}
