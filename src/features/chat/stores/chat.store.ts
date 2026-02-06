import { create } from 'zustand'
import { devtools, persist } from 'zustand/middleware'
import { immer } from 'zustand/middleware/immer'
import type { ChatMessage, Conversation, ChatState } from '../types/chat.types'

interface ChatActions {
  // Conversation actions
  setActiveConversation: (id: string | null) => void
  addConversation: (conversation: Conversation) => void
  updateConversation: (id: string, updates: Partial<Conversation>) => void
  deleteConversation: (id: string) => void

  // Message actions
  addMessage: (message: ChatMessage) => void
  updateMessage: (id: string, updates: Partial<ChatMessage>) => void
  appendToMessage: (id: string, content: string) => void
  deleteMessage: (id: string) => void
  setMessages: (messages: ChatMessage[]) => void
  clearMessages: () => void

  // UI state
  setStreaming: (isStreaming: boolean) => void
  setError: (error: string | null) => void
  reset: () => void
}

const initialState: ChatState = {
  conversations: [],
  activeConversationId: null,
  messages: [],
  isStreaming: false,
  error: null,
}

export const useChatStore = create<ChatState & ChatActions>()(
  devtools(
    persist(
      immer((set) => ({
        ...initialState,

        setActiveConversation: (id) =>
          set((state) => {
            state.activeConversationId = id
            state.messages = []
          }),

        addConversation: (conversation) =>
          set((state) => {
            state.conversations.unshift(conversation)
          }),

        updateConversation: (id, updates) =>
          set((state) => {
            const index = state.conversations.findIndex((c) => c.id === id)
            if (index !== -1) {
              state.conversations[index] = {
                ...state.conversations[index],
                ...updates,
              }
            }
          }),

        deleteConversation: (id) =>
          set((state) => {
            state.conversations = state.conversations.filter((c) => c.id !== id)
            if (state.activeConversationId === id) {
              state.activeConversationId = null
              state.messages = []
            }
          }),

        addMessage: (message) =>
          set((state) => {
            state.messages.push(message)
          }),

        updateMessage: (id, updates) =>
          set((state) => {
            const index = state.messages.findIndex((m) => m.id === id)
            if (index !== -1) {
              state.messages[index] = {
                ...state.messages[index],
                ...updates,
              }
            }
          }),

        appendToMessage: (id, content) =>
          set((state) => {
            const index = state.messages.findIndex((m) => m.id === id)
            if (index !== -1) {
              state.messages[index].content += content
            }
          }),

        deleteMessage: (id) =>
          set((state) => {
            state.messages = state.messages.filter((m) => m.id !== id)
          }),

        setMessages: (messages) =>
          set((state) => {
            state.messages = messages
          }),

        clearMessages: () =>
          set((state) => {
            state.messages = []
          }),

        setStreaming: (isStreaming) =>
          set((state) => {
            state.isStreaming = isStreaming
          }),

        setError: (error) =>
          set((state) => {
            state.error = error
          }),

        reset: () => set(initialState),
      })),
      {
        name: 'chat-storage',
        partialize: (state) => ({
          conversations: state.conversations,
        }),
      }
    ),
    { name: 'ChatStore' }
  )
)
