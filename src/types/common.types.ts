export type Theme = 'light' | 'dark' | 'system'

export interface User {
  id: string
  email: string
  name: string
  avatar?: string
  createdAt: number
}

export interface BaseEntity {
  id: string
  createdAt: number
  updatedAt: number
}

export type Status = 'idle' | 'loading' | 'success' | 'error'
