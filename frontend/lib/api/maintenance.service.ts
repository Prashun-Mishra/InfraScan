import { MaintenanceWorkOrder } from '@/types'
import { apiFetch } from './client'

export const MaintenanceService = {
  async getAll(): Promise<MaintenanceWorkOrder[]> {
    const res = await apiFetch<MaintenanceWorkOrder[]>('/api/v1/work-orders')
    return res.data
  },

  async create(order: Omit<MaintenanceWorkOrder, 'id' | 'createdAt'>): Promise<MaintenanceWorkOrder> {
    const newOrder: MaintenanceWorkOrder = {
      ...order,
      id: `WO-${new Date().getFullYear()}-${Math.floor(1000 + Math.random() * 9000)}`,
      createdAt: new Date().toISOString().split('T')[0],
    }
    const res = await apiFetch<MaintenanceWorkOrder>('/api/v1/work-orders', {
      method: 'POST',
      body: JSON.stringify(newOrder),
    })
    return res.data
  },

  async updateStatus(id: string, status: MaintenanceWorkOrder['status'], notes?: string): Promise<MaintenanceWorkOrder> {
    const res = await apiFetch<MaintenanceWorkOrder>(`/api/v1/work-orders/${id}/status`, {
      method: 'PATCH',
      body: JSON.stringify({ status, notes }),
    })
    return res.data
  },

  async delete(id: string): Promise<void> {
    await apiFetch(`/api/v1/work-orders/${id}`, { method: 'DELETE' })
  },
}
