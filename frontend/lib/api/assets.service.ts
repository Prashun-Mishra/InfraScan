import { InfrastructureAsset } from '@/types'
import { apiFetch } from './client'

export const AssetsService = {
  async getAll(): Promise<InfrastructureAsset[]> {
    const res = await apiFetch<InfrastructureAsset[]>('/api/v1/assets')
    return res.data
  },

  async getById(id: string): Promise<InfrastructureAsset | null> {
    const res = await apiFetch<InfrastructureAsset>(`/api/v1/assets/${id}`)
    return res.data
  },

  async create(asset: Omit<InfrastructureAsset, 'id' | 'openFindingsCount' | 'maintenanceHistoryCount'>): Promise<InfrastructureAsset> {
    const newAsset: InfrastructureAsset = {
      ...asset,
      id: `AST-${asset.type.slice(0, 3).toUpperCase()}-${Math.floor(1000 + Math.random() * 9000)}`,
      openFindingsCount: 0,
      maintenanceHistoryCount: 0,
    }
    const res = await apiFetch<InfrastructureAsset>('/api/v1/assets', {
      method: 'POST',
      body: JSON.stringify(newAsset),
    })
    return res.data
  },

  async update(id: string, updates: Partial<InfrastructureAsset>): Promise<InfrastructureAsset> {
    const res = await apiFetch<InfrastructureAsset>(`/api/v1/assets/${id}`, {
      method: 'PATCH',
      body: JSON.stringify(updates),
    })
    return res.data
  },

  async delete(id: string): Promise<void> {
    await apiFetch(`/api/v1/assets/${id}`, { method: 'DELETE' })
  },
}
