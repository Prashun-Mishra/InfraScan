import { InspectionReport } from '@/types'
import { apiFetch } from './client'

export const ReportsService = {
  async getAll(): Promise<InspectionReport[]> {
    const res = await apiFetch<InspectionReport[]>('/api/v1/reports')
    return res.data
  },

  async getById(id: string): Promise<InspectionReport | null> {
    const res = await apiFetch<InspectionReport>(`/api/v1/reports/${id}`)
    return res.data
  },

  async generate(data: Omit<InspectionReport, 'id' | 'generatedAt'>): Promise<InspectionReport> {
    const newReport: InspectionReport = {
      ...data,
      id: `RPT-${new Date().getFullYear()}-${Math.floor(1000 + Math.random() * 9000)}`,
      generatedAt: new Date().toISOString(),
    }
    const res = await apiFetch<InspectionReport>('/api/v1/reports/generate', {
      method: 'POST',
      body: JSON.stringify(newReport),
    })
    return res.data
  },

  async delete(id: string): Promise<void> {
    await apiFetch(`/api/v1/reports/${id}`, { method: 'DELETE' })
  },
}
