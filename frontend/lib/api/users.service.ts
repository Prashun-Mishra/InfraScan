import { User, UserRole } from '@/types'
import { apiFetch } from './client'

export const UsersService = {
  async getAll(): Promise<User[]> {
    const res = await apiFetch<User[]>('/api/v1/auth/users')
    return res.data
  },

  async create(user: Omit<User, 'id'>): Promise<User> {
    const res = await apiFetch<User>('/api/v1/auth/users', {
      method: 'POST',
      body: JSON.stringify(user),
    })
    return res.data
  },

  async updateRole(id: string, role: UserRole): Promise<User> {
    const res = await apiFetch<User>(`/api/v1/auth/users/${id}`, {
      method: 'PATCH',
      body: JSON.stringify({ role }),
    })
    return res.data
  },

  async toggleStatus(id: string, newStatus: 'Active' | 'Inactive'): Promise<User> {
    const res = await apiFetch<User>(`/api/v1/auth/users/${id}`, {
      method: 'PATCH',
      body: JSON.stringify({ status: newStatus }),
    })
    return res.data
  },

  async delete(id: string): Promise<void> {
    await apiFetch(`/api/v1/auth/users/${id}`, { method: 'DELETE' })
  },
}

