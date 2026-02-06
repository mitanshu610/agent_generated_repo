import { create } from 'zustand'
import { devtools, persist } from 'zustand/middleware'

interface PreferencesState {
  // Theme
  theme: 'light' | 'dark' | 'system'

  // Chat preferences
  defaultModel: string
  sendOnEnter: boolean
  showTokenUsage: boolean

  // Accessibility
  reduceMotion: boolean
  fontSize: 'sm' | 'md' | 'lg'

  // Actions
  setTheme: (theme: 'light' | 'dark' | 'system') => void
  setDefaultModel: (model: string) => void
  setSendOnEnter: (value: boolean) => void
  setShowTokenUsage: (value: boolean) => void
  setReduceMotion: (value: boolean) => void
  setFontSize: (size: 'sm' | 'md' | 'lg') => void
  reset: () => void
}

const initialState = {
  theme: 'system' as const,
  defaultModel: 'gpt-4o',
  sendOnEnter: true,
  showTokenUsage: true,
  reduceMotion: false,
  fontSize: 'md' as const,
}

export const usePreferencesStore = create<PreferencesState>()(
  devtools(
    persist(
      (set) => ({
        ...initialState,

        setTheme: (theme) => set({ theme }),

        setDefaultModel: (model) => set({ defaultModel: model }),

        setSendOnEnter: (value) => set({ sendOnEnter: value }),

        setShowTokenUsage: (value) => set({ showTokenUsage: value }),

        setReduceMotion: (value) => set({ reduceMotion: value }),

        setFontSize: (size) => set({ fontSize: size }),

        reset: () => set(initialState),
      }),
      { name: 'preferences' }
    ),
    { name: 'PreferencesStore' }
  )
)
