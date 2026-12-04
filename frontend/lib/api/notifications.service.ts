import { NotificationItem } from '@/types'
import { apiFetch } from './client'

export const NotificationsService = {
  async getAll(): Promise<NotificationItem[]> {
    const res = await apiFetch<NotificationItem[]>('/api/v1/notifications')
    return res.data
  },

  async markAsRead(id: string): Promise<void> {
    await apiFetch(`/api/v1/notifications/${id}/read`, { method: 'POST' })
  },

  async markAllAsRead(): Promise<void> {
    await apiFetch('/api/v1/notifications/read-all', { method: 'POST' })
  },
}
