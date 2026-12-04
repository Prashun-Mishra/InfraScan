import { apiFetch } from './client'

export type WorkspacePreferences = {
  measurementUnit: string
  autoEnhance: boolean
  alertThreshold: string
  notificationInspectionAssigned: boolean
  notificationCriticalDamage: boolean
  notificationWorkOrderClosed: boolean
}

export const DEFAULT_PREFERENCES: WorkspacePreferences = {
  measurementUnit: 'Pixel Dimensions (Default Uncalibrated)',
  autoEnhance: true,
  alertThreshold: 'Severe',
  notificationInspectionAssigned: true,
  notificationCriticalDamage: true,
  notificationWorkOrderClosed: true,
}

export const PreferencesService = {
  async get(): Promise<WorkspacePreferences> {
    const response = await apiFetch<{ preferences: Partial<WorkspacePreferences> }>('/api/v1/preferences/me')
    return { ...DEFAULT_PREFERENCES, ...response.data.preferences }
  },

  async save(preferences: WorkspacePreferences): Promise<WorkspacePreferences> {
    const response = await apiFetch<{ preferences: WorkspacePreferences }>('/api/v1/preferences/me', {
      method: 'PUT',
      body: JSON.stringify({ preferences }),
    })
    return response.data.preferences
  },
}