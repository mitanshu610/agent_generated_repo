# CLAUDE_FRONTEND.md

This file is the **authoritative coding contract** for Claude Code (claude.ai/code) when working on the frontend of this repository.

If there is ambiguity, Claude must follow this file strictly.
If there is conflict, **this file wins**.

---

# CODING CONTRACT (NON-NEGOTIABLE)

Claude: you MUST implement frontend code changes according to the rules below.
Do not invent alternative architectures, shortcuts, or partial implementations.

This frontend MUST conform to the **GOAT React Frontend Template** with:
- React 18+ with TypeScript
- shadcn/ui component library
- Tailwind CSS for styling
- TanStack Query for server state
- Zustand for client state
- React Hook Form + Zod for forms
- Full accessibility (WCAG 2.1 AA)

Failure modes you must avoid:
- Inline styles instead of Tailwind
- Any-typed components
- Missing accessibility attributes
- Uncontrolled re-renders
- Client state for server data
- Import-time side effects

---

## Target Architecture: GOAT React Frontend Template

The system MUST include:

### Core Platform
- **React 18+** with concurrent features
- **TypeScript** (strict mode)
- **Vite** for build tooling
- **Tailwind CSS** for styling
- **shadcn/ui** component library

### State Management (Required)
- **TanStack Query** for server state (API data)
- **Zustand** for client state (UI state, preferences)
- **React Hook Form** for form state
- **Zod** for validation schemas

### UI/UX (Required)
- **shadcn/ui** components (copy-paste, fully owned)
- **Radix UI** primitives (accessibility)
- **Tailwind CSS** utilities
- **CSS Variables** for theming
- **Dark/Light mode** support

### Chat Interface (Required for AI apps)
- **Streaming response** support
- **Markdown rendering** with syntax highlighting
- **Code block** handling
- **Message history** management
- **Token usage** display

---

## Non-Negotiable Technical Rules

### TypeScript Discipline
- **Strict mode** enabled (`"strict": true`)
- No `any` types (use `unknown` if needed)
- All props must be typed
- All API responses must be typed
- Use `satisfies` for type narrowing

### Component Rules
- Functional components only (no class components)
- Use `React.FC` sparingly (prefer explicit return types)
- All components must be accessible
- No inline styles (use Tailwind)
- No CSS-in-JS (use Tailwind)

### State Management Rules
- Server state → TanStack Query
- Client state → Zustand
- Form state → React Hook Form
- URL state → React Router / Next.js
- Never mix concerns

### File Naming Conventions
- Components: `PascalCase.tsx` (e.g., `ChatMessage.tsx`)
- Hooks: `use-kebab-case.ts` (e.g., `use-chat-messages.ts`)
- Utilities: `kebab-case.ts` (e.g., `format-date.ts`)
- Types: `kebab-case.types.ts` (e.g., `chat.types.ts`)
- Constants: `SCREAMING_SNAKE_CASE` in `constants.ts`

---

## Folder Structure (MANDATORY)

```
src/
├── app/                          # App entry, routing, providers
│   ├── App.tsx                   # Root component
│   ├── providers.tsx             # All context providers
│   ├── routes.tsx                # Route definitions
│   └── main.tsx                  # Entry point
│
├── components/                   # Shared components
│   ├── ui/                       # shadcn/ui components (DO NOT MODIFY CORE)
│   │   ├── button.tsx
│   │   ├── card.tsx
│   │   ├── dialog.tsx
│   │   ├── input.tsx
│   │   └── ...
│   ├── common/                   # App-wide reusable components
│   │   ├── loading-spinner.tsx
│   │   ├── error-boundary.tsx
│   │   ├── page-header.tsx
│   │   └── ...
│   └── layouts/                  # Layout components
│       ├── root-layout.tsx
│       ├── sidebar-layout.tsx
│       └── chat-layout.tsx
│
├── features/                     # Feature modules (domain-driven)
│   ├── chat/                     # Chat feature
│   │   ├── components/           # Chat-specific components
│   │   │   ├── chat-container.tsx
│   │   │   ├── chat-input.tsx
│   │   │   ├── chat-message.tsx
│   │   │   ├── chat-message-list.tsx
│   │   │   ├── chat-sidebar.tsx
│   │   │   └── streaming-message.tsx
│   │   ├── hooks/                # Chat-specific hooks
│   │   │   ├── use-chat.ts
│   │   │   ├── use-chat-messages.ts
│   │   │   └── use-streaming.ts
│   │   ├── api/                  # Chat API calls
│   │   │   ├── chat.api.ts
│   │   │   └── chat.queries.ts
│   │   ├── stores/               # Chat state (Zustand)
│   │   │   └── chat.store.ts
│   │   ├── types/                # Chat types
│   │   │   └── chat.types.ts
│   │   ├── utils/                # Chat utilities
│   │   │   └── message-parser.ts
│   │   └── index.ts              # Public API (barrel file)
│   │
│   ├── auth/                     # Authentication feature
│   │   ├── components/
│   │   ├── hooks/
│   │   ├── api/
│   │   ├── stores/
│   │   └── index.ts
│   │
│   └── market-analysis/          # Market analysis feature
│       ├── components/
│       ├── hooks/
│       ├── api/
│       └── index.ts
│
├── hooks/                        # Global custom hooks
│   ├── use-debounce.ts
│   ├── use-local-storage.ts
│   ├── use-media-query.ts
│   └── use-toast.ts
│
├── lib/                          # Library configurations
│   ├── api-client.ts             # Axios/fetch configuration
│   ├── query-client.ts           # TanStack Query client
│   └── utils.ts                  # shadcn/ui cn() utility
│
├── stores/                       # Global Zustand stores
│   ├── ui.store.ts               # UI state (sidebar, modals)
│   ├── preferences.store.ts      # User preferences
│   └── index.ts
│
├── types/                        # Global TypeScript types
│   ├── api.types.ts              # API response types
│   ├── common.types.ts           # Shared types
│   └── index.ts
│
├── utils/                        # Global utilities
│   ├── format-date.ts
│   ├── format-number.ts
│   ├── cn.ts                     # Class name utility
│   └── index.ts
│
├── config/                       # Configuration
│   ├── env.ts                    # Environment variables
│   ├── constants.ts              # App constants
│   └── api.config.ts             # API configuration
│
├── styles/                       # Global styles
│   ├── globals.css               # Tailwind imports + CSS variables
│   └── themes/                   # Theme definitions
│       ├── light.css
│       └── dark.css
│
└── assets/                       # Static assets
    ├── icons/
    ├── images/
    └── fonts/
```

---

## shadcn/ui Component Library (MANDATORY)

### Available Components

Claude MUST use shadcn/ui components. The complete component list:

#### Layout & Navigation
| Component | Use Case |
|-----------|----------|
| `Accordion` | Expandable content sections |
| `Breadcrumb` | Navigation hierarchy |
| `Card` | Content containers |
| `Collapsible` | Toggle visibility |
| `Navigation Menu` | Top navigation |
| `Resizable` | Resizable panels |
| `Scroll Area` | Custom scrollbars |
| `Separator` | Visual dividers |
| `Sheet` | Slide-out panels |
| `Sidebar` | Side navigation |
| `Tabs` | Tabbed content |

#### Forms & Inputs
| Component | Use Case |
|-----------|----------|
| `Button` | Actions, submissions |
| `Checkbox` | Boolean selection |
| `Combobox` | Searchable select |
| `Command` | Command palette |
| `Date Picker` | Date selection |
| `Form` | Form wrapper with validation |
| `Input` | Text input |
| `Input OTP` | One-time password |
| `Label` | Form labels |
| `Radio Group` | Single selection |
| `Select` | Dropdown selection |
| `Slider` | Range selection |
| `Switch` | Toggle |
| `Textarea` | Multi-line text |

#### Feedback & Overlays
| Component | Use Case |
|-----------|----------|
| `Alert` | Inline messages |
| `Alert Dialog` | Confirmation dialogs |
| `Dialog` | Modal dialogs |
| `Drawer` | Bottom/side drawers |
| `Hover Card` | Hover previews |
| `Popover` | Floating content |
| `Progress` | Progress indicators |
| `Skeleton` | Loading placeholders |
| `Sonner` | Toast notifications |
| `Spinner` | Loading spinner |
| `Toast` | Notifications |
| `Tooltip` | Hover hints |

#### Data Display
| Component | Use Case |
|-----------|----------|
| `Avatar` | User avatars |
| `Badge` | Status indicators |
| `Calendar` | Date display |
| `Carousel` | Image/content slider |
| `Chart` | Data visualization |
| `Data Table` | Tabular data |
| `Table` | Simple tables |

#### Menus
| Component | Use Case |
|-----------|----------|
| `Context Menu` | Right-click menu |
| `Dropdown Menu` | Action menu |
| `Menubar` | App menu bar |

### Installing shadcn/ui Components

```bash
# Initialize shadcn/ui (first time)
npx shadcn@latest init

# Add individual components
npx shadcn@latest add button
npx shadcn@latest add card
npx shadcn@latest add dialog
npx shadcn@latest add input
npx shadcn@latest add form

# Add all components (if needed)
npx shadcn@latest add --all
```

### shadcn/ui Configuration

```json
// components.json
{
  "$schema": "https://ui.shadcn.com/schema.json",
  "style": "default",
  "rsc": false,
  "tsx": true,
  "tailwind": {
    "config": "tailwind.config.js",
    "css": "src/styles/globals.css",
    "baseColor": "neutral",
    "cssVariables": true,
    "prefix": ""
  },
  "aliases": {
    "components": "@/components",
    "utils": "@/lib/utils",
    "ui": "@/components/ui",
    "lib": "@/lib",
    "hooks": "@/hooks"
  }
}
```

---

## Chat Interface Components (MANDATORY)

For AI chat applications, use these patterns:

### Chat Component Structure

```
features/chat/
├── components/
│   ├── chat-container.tsx        # Main chat wrapper
│   ├── chat-input.tsx            # Message input with send button
│   ├── chat-message.tsx          # Single message component
│   ├── chat-message-list.tsx     # Virtualized message list
│   ├── chat-sidebar.tsx          # Conversation list
│   ├── chat-header.tsx           # Chat header with actions
│   ├── streaming-message.tsx     # Streaming response display
│   ├── code-block.tsx            # Syntax-highlighted code
│   ├── markdown-renderer.tsx     # Markdown content
│   ├── thinking-indicator.tsx    # AI thinking animation
│   ├── token-usage.tsx           # Token count display
│   └── message-actions.tsx       # Copy, regenerate, etc.
├── hooks/
│   ├── use-chat.ts               # Main chat hook
│   ├── use-chat-messages.ts      # Message management
│   ├── use-streaming.ts          # SSE/streaming handler
│   ├── use-scroll-to-bottom.ts   # Auto-scroll behavior
│   └── use-chat-input.ts         # Input state management
├── api/
│   ├── chat.api.ts               # API calls
│   └── chat.queries.ts           # TanStack Query hooks
├── stores/
│   └── chat.store.ts             # Zustand store
├── types/
│   └── chat.types.ts             # Type definitions
└── index.ts                      # Public exports
```

### Chat Types Pattern

```typescript
// =============================================================================
// features/chat/types/chat.types.ts
// =============================================================================

export type MessageRole = 'user' | 'assistant' | 'system';

export type MessageStatus = 'pending' | 'streaming' | 'complete' | 'error';

export interface ChatMessage {
  id: string;
  conversationId: string;
  role: MessageRole;
  content: string;
  status: MessageStatus;
  createdAt: number; // Epoch timestamp
  updatedAt: number;
  metadata?: {
    model?: string;
    tokenUsage?: TokenUsage;
    sources?: Source[];
    thinkingContent?: string;
  };
}

export interface TokenUsage {
  promptTokens: number;
  completionTokens: number;
  totalTokens: number;
}

export interface Source {
  title: string;
  url: string;
  snippet?: string;
}

export interface Conversation {
  id: string;
  title: string;
  createdAt: number;
  updatedAt: number;
  messageCount: number;
  lastMessage?: string;
}

export interface ChatState {
  conversations: Conversation[];
  activeConversationId: string | null;
  messages: ChatMessage[];
  isStreaming: boolean;
  error: string | null;
}

export interface SendMessageRequest {
  conversationId?: string;
  content: string;
  model?: string;
}

export interface SendMessageResponse {
  conversationId: string;
  messageId: string;
}

export interface StreamChunk {
  type: 'content' | 'thinking' | 'done' | 'error';
  content?: string;
  tokenUsage?: TokenUsage;
  error?: string;
}
```

### Chat Store Pattern (Zustand)

```typescript
// =============================================================================
// features/chat/stores/chat.store.ts
// =============================================================================

import { create } from 'zustand';
import { devtools, persist } from 'zustand/middleware';
import { immer } from 'zustand/middleware/immer';
import type { ChatMessage, Conversation, ChatState } from '../types/chat.types';

interface ChatActions {
  // Conversation actions
  setActiveConversation: (id: string | null) => void;
  addConversation: (conversation: Conversation) => void;
  updateConversation: (id: string, updates: Partial<Conversation>) => void;
  deleteConversation: (id: string) => void;

  // Message actions
  addMessage: (message: ChatMessage) => void;
  updateMessage: (id: string, updates: Partial<ChatMessage>) => void;
  appendToMessage: (id: string, content: string) => void;
  deleteMessage: (id: string) => void;
  clearMessages: () => void;

  // UI state
  setStreaming: (isStreaming: boolean) => void;
  setError: (error: string | null) => void;
  reset: () => void;
}

const initialState: ChatState = {
  conversations: [],
  activeConversationId: null,
  messages: [],
  isStreaming: false,
  error: null,
};

export const useChatStore = create<ChatState & ChatActions>()(
  devtools(
    persist(
      immer((set) => ({
        ...initialState,

        setActiveConversation: (id) =>
          set((state) => {
            state.activeConversationId = id;
            state.messages = []; // Clear messages when switching
          }),

        addConversation: (conversation) =>
          set((state) => {
            state.conversations.unshift(conversation);
          }),

        updateConversation: (id, updates) =>
          set((state) => {
            const index = state.conversations.findIndex((c) => c.id === id);
            if (index !== -1) {
              state.conversations[index] = {
                ...state.conversations[index],
                ...updates,
              };
            }
          }),

        deleteConversation: (id) =>
          set((state) => {
            state.conversations = state.conversations.filter((c) => c.id !== id);
            if (state.activeConversationId === id) {
              state.activeConversationId = null;
              state.messages = [];
            }
          }),

        addMessage: (message) =>
          set((state) => {
            state.messages.push(message);
          }),

        updateMessage: (id, updates) =>
          set((state) => {
            const index = state.messages.findIndex((m) => m.id === id);
            if (index !== -1) {
              state.messages[index] = {
                ...state.messages[index],
                ...updates,
              };
            }
          }),

        appendToMessage: (id, content) =>
          set((state) => {
            const index = state.messages.findIndex((m) => m.id === id);
            if (index !== -1) {
              state.messages[index].content += content;
            }
          }),

        deleteMessage: (id) =>
          set((state) => {
            state.messages = state.messages.filter((m) => m.id !== id);
          }),

        clearMessages: () =>
          set((state) => {
            state.messages = [];
          }),

        setStreaming: (isStreaming) =>
          set((state) => {
            state.isStreaming = isStreaming;
          }),

        setError: (error) =>
          set((state) => {
            state.error = error;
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
);
```

### Chat API Pattern

```typescript
// =============================================================================
// features/chat/api/chat.api.ts
// =============================================================================

import { apiClient } from '@/lib/api-client';
import type {
  Conversation,
  ChatMessage,
  SendMessageRequest,
  SendMessageResponse,
  StreamChunk,
} from '../types/chat.types';

const CHAT_BASE_URL = '/v1.0/chat';

export const chatApi = {
  // Conversations
  getConversations: async (): Promise<Conversation[]> => {
    const response = await apiClient.get(`${CHAT_BASE_URL}/conversations`);
    return response.data.data;
  },

  getConversation: async (id: string): Promise<Conversation> => {
    const response = await apiClient.get(`${CHAT_BASE_URL}/conversations/${id}`);
    return response.data.data;
  },

  createConversation: async (title?: string): Promise<Conversation> => {
    const response = await apiClient.post(`${CHAT_BASE_URL}/conversations`, { title });
    return response.data.data;
  },

  deleteConversation: async (id: string): Promise<void> => {
    await apiClient.delete(`${CHAT_BASE_URL}/conversations/${id}`);
  },

  // Messages
  getMessages: async (conversationId: string): Promise<ChatMessage[]> => {
    const response = await apiClient.get(
      `${CHAT_BASE_URL}/conversations/${conversationId}/messages`
    );
    return response.data.data;
  },

  sendMessage: async (request: SendMessageRequest): Promise<SendMessageResponse> => {
    const response = await apiClient.post(`${CHAT_BASE_URL}/messages`, request);
    return response.data.data;
  },

  // Streaming
  streamMessage: async function* (
    request: SendMessageRequest
  ): AsyncGenerator<StreamChunk> {
    const response = await fetch(`${import.meta.env.VITE_API_URL}${CHAT_BASE_URL}/stream`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        Authorization: `Bearer ${localStorage.getItem('token')}`,
      },
      body: JSON.stringify(request),
    });

    if (!response.ok) {
      throw new Error(`HTTP error! status: ${response.status}`);
    }

    const reader = response.body?.getReader();
    if (!reader) throw new Error('No reader available');

    const decoder = new TextDecoder();
    let buffer = '';

    while (true) {
      const { done, value } = await reader.read();
      if (done) break;

      buffer += decoder.decode(value, { stream: true });
      const lines = buffer.split('\n');
      buffer = lines.pop() || '';

      for (const line of lines) {
        if (line.startsWith('data: ')) {
          const data = line.slice(6);
          if (data === '[DONE]') {
            yield { type: 'done' };
            return;
          }
          try {
            yield JSON.parse(data) as StreamChunk;
          } catch {
            // Skip invalid JSON
          }
        }
      }
    }
  },
};
```

### Chat TanStack Query Hooks

```typescript
// =============================================================================
// features/chat/api/chat.queries.ts
// =============================================================================

import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { chatApi } from './chat.api';
import type { SendMessageRequest } from '../types/chat.types';

// Query keys factory
export const chatKeys = {
  all: ['chat'] as const,
  conversations: () => [...chatKeys.all, 'conversations'] as const,
  conversation: (id: string) => [...chatKeys.conversations(), id] as const,
  messages: (conversationId: string) =>
    [...chatKeys.all, 'messages', conversationId] as const,
};

// Conversations
export function useConversations() {
  return useQuery({
    queryKey: chatKeys.conversations(),
    queryFn: chatApi.getConversations,
    staleTime: 1000 * 60 * 5, // 5 minutes
  });
}

export function useConversation(id: string) {
  return useQuery({
    queryKey: chatKeys.conversation(id),
    queryFn: () => chatApi.getConversation(id),
    enabled: !!id,
  });
}

export function useCreateConversation() {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: (title?: string) => chatApi.createConversation(title),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: chatKeys.conversations() });
    },
  });
}

export function useDeleteConversation() {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: chatApi.deleteConversation,
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: chatKeys.conversations() });
    },
  });
}

// Messages
export function useMessages(conversationId: string) {
  return useQuery({
    queryKey: chatKeys.messages(conversationId),
    queryFn: () => chatApi.getMessages(conversationId),
    enabled: !!conversationId,
  });
}

export function useSendMessage() {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: (request: SendMessageRequest) => chatApi.sendMessage(request),
    onSuccess: (_, variables) => {
      if (variables.conversationId) {
        queryClient.invalidateQueries({
          queryKey: chatKeys.messages(variables.conversationId),
        });
      }
    },
  });
}
```

### Chat Hook Pattern

```typescript
// =============================================================================
// features/chat/hooks/use-chat.ts
// =============================================================================

import { useCallback, useRef } from 'react';
import { v4 as uuidv4 } from 'uuid';
import { useChatStore } from '../stores/chat.store';
import { chatApi } from '../api/chat.api';
import { useMessages, useCreateConversation } from '../api/chat.queries';
import type { ChatMessage, StreamChunk } from '../types/chat.types';

interface UseChatOptions {
  conversationId?: string;
  model?: string;
  onError?: (error: Error) => void;
}

export function useChat(options: UseChatOptions = {}) {
  const { conversationId, model = 'gpt-4o', onError } = options;

  const abortControllerRef = useRef<AbortController | null>(null);

  const {
    messages,
    isStreaming,
    error,
    activeConversationId,
    addMessage,
    updateMessage,
    appendToMessage,
    setStreaming,
    setError,
    setActiveConversation,
  } = useChatStore();

  const { data: historicalMessages } = useMessages(conversationId || '');
  const createConversation = useCreateConversation();

  const sendMessage = useCallback(
    async (content: string) => {
      if (!content.trim() || isStreaming) return;

      setError(null);
      setStreaming(true);

      // Create user message
      const userMessage: ChatMessage = {
        id: uuidv4(),
        conversationId: conversationId || '',
        role: 'user',
        content: content.trim(),
        status: 'complete',
        createdAt: Date.now(),
        updatedAt: Date.now(),
      };
      addMessage(userMessage);

      // Create placeholder assistant message
      const assistantMessageId = uuidv4();
      const assistantMessage: ChatMessage = {
        id: assistantMessageId,
        conversationId: conversationId || '',
        role: 'assistant',
        content: '',
        status: 'streaming',
        createdAt: Date.now(),
        updatedAt: Date.now(),
        metadata: { model },
      };
      addMessage(assistantMessage);

      try {
        // Create new conversation if needed
        let targetConversationId = conversationId;
        if (!targetConversationId) {
          const newConversation = await createConversation.mutateAsync(
            content.slice(0, 50)
          );
          targetConversationId = newConversation.id;
          setActiveConversation(targetConversationId);
        }

        // Stream the response
        abortControllerRef.current = new AbortController();

        for await (const chunk of chatApi.streamMessage({
          conversationId: targetConversationId,
          content,
          model,
        })) {
          if (abortControllerRef.current?.signal.aborted) break;

          switch (chunk.type) {
            case 'content':
              appendToMessage(assistantMessageId, chunk.content || '');
              break;
            case 'thinking':
              updateMessage(assistantMessageId, {
                metadata: {
                  ...assistantMessage.metadata,
                  thinkingContent:
                    (assistantMessage.metadata?.thinkingContent || '') +
                    (chunk.content || ''),
                },
              });
              break;
            case 'done':
              updateMessage(assistantMessageId, {
                status: 'complete',
                updatedAt: Date.now(),
                metadata: {
                  ...assistantMessage.metadata,
                  tokenUsage: chunk.tokenUsage,
                },
              });
              break;
            case 'error':
              throw new Error(chunk.error);
          }
        }
      } catch (err) {
        const error = err instanceof Error ? err : new Error('Unknown error');
        setError(error.message);
        updateMessage(assistantMessageId, {
          status: 'error',
          content: `Error: ${error.message}`,
        });
        onError?.(error);
      } finally {
        setStreaming(false);
        abortControllerRef.current = null;
      }
    },
    [
      conversationId,
      model,
      isStreaming,
      addMessage,
      updateMessage,
      appendToMessage,
      setStreaming,
      setError,
      setActiveConversation,
      createConversation,
      onError,
    ]
  );

  const stopStreaming = useCallback(() => {
    abortControllerRef.current?.abort();
    setStreaming(false);
  }, [setStreaming]);

  const regenerateLastMessage = useCallback(async () => {
    const lastUserMessage = [...messages]
      .reverse()
      .find((m) => m.role === 'user');
    if (lastUserMessage) {
      // Remove the last assistant message
      const lastAssistantIndex = messages.findIndex(
        (m) => m.role === 'assistant' && m.createdAt > lastUserMessage.createdAt
      );
      if (lastAssistantIndex !== -1) {
        // Would need deleteMessage here
      }
      await sendMessage(lastUserMessage.content);
    }
  }, [messages, sendMessage]);

  return {
    messages: historicalMessages || messages,
    isStreaming,
    error,
    activeConversationId,
    sendMessage,
    stopStreaming,
    regenerateLastMessage,
  };
}
```

### Chat Message Component

```typescript
// =============================================================================
// features/chat/components/chat-message.tsx
// =============================================================================

import { memo, useMemo } from 'react';
import { cn } from '@/lib/utils';
import { Avatar, AvatarFallback, AvatarImage } from '@/components/ui/avatar';
import { Button } from '@/components/ui/button';
import { Copy, RotateCcw, ThumbsUp, ThumbsDown } from 'lucide-react';
import { MarkdownRenderer } from './markdown-renderer';
import { ThinkingIndicator } from './thinking-indicator';
import { TokenUsage } from './token-usage';
import type { ChatMessage as ChatMessageType } from '../types/chat.types';

interface ChatMessageProps {
  message: ChatMessageType;
  isStreaming?: boolean;
  onRegenerate?: () => void;
  onCopy?: (content: string) => void;
}

export const ChatMessage = memo(function ChatMessage({
  message,
  isStreaming = false,
  onRegenerate,
  onCopy,
}: ChatMessageProps) {
  const isUser = message.role === 'user';
  const isAssistant = message.role === 'assistant';

  const formattedTime = useMemo(() => {
    return new Date(message.createdAt).toLocaleTimeString([], {
      hour: '2-digit',
      minute: '2-digit',
    });
  }, [message.createdAt]);

  return (
    <div
      className={cn(
        'group flex gap-4 px-4 py-6',
        isUser ? 'bg-transparent' : 'bg-muted/50'
      )}
      role="article"
      aria-label={`${message.role} message`}
    >
      {/* Avatar */}
      <Avatar className="h-8 w-8 shrink-0">
        {isUser ? (
          <>
            <AvatarImage src="/user-avatar.png" alt="User" />
            <AvatarFallback>U</AvatarFallback>
          </>
        ) : (
          <>
            <AvatarImage src="/ai-avatar.png" alt="AI" />
            <AvatarFallback className="bg-primary text-primary-foreground">
              AI
            </AvatarFallback>
          </>
        )}
      </Avatar>

      {/* Content */}
      <div className="flex-1 space-y-2 overflow-hidden">
        <div className="flex items-center gap-2">
          <span className="font-semibold">
            {isUser ? 'You' : 'Assistant'}
          </span>
          <span className="text-xs text-muted-foreground">{formattedTime}</span>
        </div>

        {/* Thinking indicator */}
        {isAssistant && message.metadata?.thinkingContent && (
          <ThinkingIndicator content={message.metadata.thinkingContent} />
        )}

        {/* Message content */}
        <div className="prose prose-neutral dark:prose-invert max-w-none">
          {isStreaming && message.status === 'streaming' ? (
            <div className="flex items-center gap-2">
              <MarkdownRenderer content={message.content} />
              <span className="inline-block h-4 w-2 animate-pulse bg-primary" />
            </div>
          ) : (
            <MarkdownRenderer content={message.content} />
          )}
        </div>

        {/* Token usage */}
        {isAssistant && message.metadata?.tokenUsage && (
          <TokenUsage usage={message.metadata.tokenUsage} />
        )}

        {/* Actions */}
        {isAssistant && message.status === 'complete' && (
          <div className="flex items-center gap-1 opacity-0 transition-opacity group-hover:opacity-100">
            <Button
              variant="ghost"
              size="icon"
              className="h-8 w-8"
              onClick={() => onCopy?.(message.content)}
              aria-label="Copy message"
            >
              <Copy className="h-4 w-4" />
            </Button>
            <Button
              variant="ghost"
              size="icon"
              className="h-8 w-8"
              onClick={onRegenerate}
              aria-label="Regenerate response"
            >
              <RotateCcw className="h-4 w-4" />
            </Button>
            <Button
              variant="ghost"
              size="icon"
              className="h-8 w-8"
              aria-label="Good response"
            >
              <ThumbsUp className="h-4 w-4" />
            </Button>
            <Button
              variant="ghost"
              size="icon"
              className="h-8 w-8"
              aria-label="Bad response"
            >
              <ThumbsDown className="h-4 w-4" />
            </Button>
          </div>
        )}
      </div>
    </div>
  );
});
```

### Chat Input Component

```typescript
// =============================================================================
// features/chat/components/chat-input.tsx
// =============================================================================

import { useState, useCallback, useRef, KeyboardEvent } from 'react';
import { cn } from '@/lib/utils';
import { Button } from '@/components/ui/button';
import { Textarea } from '@/components/ui/textarea';
import { Send, Square, Paperclip, Mic } from 'lucide-react';

interface ChatInputProps {
  onSend: (message: string) => void;
  onStop?: () => void;
  isStreaming?: boolean;
  disabled?: boolean;
  placeholder?: string;
  maxLength?: number;
  className?: string;
}

export function ChatInput({
  onSend,
  onStop,
  isStreaming = false,
  disabled = false,
  placeholder = 'Type a message...',
  maxLength = 10000,
  className,
}: ChatInputProps) {
  const [value, setValue] = useState('');
  const textareaRef = useRef<HTMLTextAreaElement>(null);

  const handleSend = useCallback(() => {
    if (value.trim() && !disabled && !isStreaming) {
      onSend(value.trim());
      setValue('');
      // Reset textarea height
      if (textareaRef.current) {
        textareaRef.current.style.height = 'auto';
      }
    }
  }, [value, disabled, isStreaming, onSend]);

  const handleKeyDown = useCallback(
    (e: KeyboardEvent<HTMLTextAreaElement>) => {
      if (e.key === 'Enter' && !e.shiftKey) {
        e.preventDefault();
        handleSend();
      }
    },
    [handleSend]
  );

  const handleChange = useCallback(
    (e: React.ChangeEvent<HTMLTextAreaElement>) => {
      const newValue = e.target.value;
      if (newValue.length <= maxLength) {
        setValue(newValue);
        // Auto-resize textarea
        e.target.style.height = 'auto';
        e.target.style.height = `${Math.min(e.target.scrollHeight, 200)}px`;
      }
    },
    [maxLength]
  );

  const characterCount = value.length;
  const isNearLimit = characterCount > maxLength * 0.9;

  return (
    <div
      className={cn(
        'border-t bg-background p-4',
        className
      )}
    >
      <div className="mx-auto max-w-3xl">
        <div className="relative flex items-end gap-2">
          {/* Attachment button */}
          <Button
            variant="ghost"
            size="icon"
            className="shrink-0"
            disabled={disabled || isStreaming}
            aria-label="Attach file"
          >
            <Paperclip className="h-5 w-5" />
          </Button>

          {/* Text input */}
          <div className="relative flex-1">
            <Textarea
              ref={textareaRef}
              value={value}
              onChange={handleChange}
              onKeyDown={handleKeyDown}
              placeholder={placeholder}
              disabled={disabled || isStreaming}
              className="min-h-[44px] max-h-[200px] resize-none pr-12"
              rows={1}
              aria-label="Message input"
            />

            {/* Character count */}
            {isNearLimit && (
              <span
                className={cn(
                  'absolute bottom-2 right-2 text-xs',
                  characterCount >= maxLength
                    ? 'text-destructive'
                    : 'text-muted-foreground'
                )}
              >
                {characterCount}/{maxLength}
              </span>
            )}
          </div>

          {/* Voice input button */}
          <Button
            variant="ghost"
            size="icon"
            className="shrink-0"
            disabled={disabled || isStreaming}
            aria-label="Voice input"
          >
            <Mic className="h-5 w-5" />
          </Button>

          {/* Send/Stop button */}
          {isStreaming ? (
            <Button
              variant="destructive"
              size="icon"
              onClick={onStop}
              aria-label="Stop generating"
            >
              <Square className="h-5 w-5" />
            </Button>
          ) : (
            <Button
              variant="default"
              size="icon"
              onClick={handleSend}
              disabled={!value.trim() || disabled}
              aria-label="Send message"
            >
              <Send className="h-5 w-5" />
            </Button>
          )}
        </div>

        {/* Helper text */}
        <p className="mt-2 text-center text-xs text-muted-foreground">
          Press Enter to send, Shift + Enter for new line
        </p>
      </div>
    </div>
  );
}
```

### Chat Container Component

```typescript
// =============================================================================
// features/chat/components/chat-container.tsx
// =============================================================================

import { useRef, useEffect, useCallback } from 'react';
import { ChatMessage } from './chat-message';
import { ChatInput } from './chat-input';
import { ChatHeader } from './chat-header';
import { ScrollArea } from '@/components/ui/scroll-area';
import { useChat } from '../hooks/use-chat';
import { useToast } from '@/hooks/use-toast';

interface ChatContainerProps {
  conversationId?: string;
  model?: string;
}

export function ChatContainer({ conversationId, model }: ChatContainerProps) {
  const scrollRef = useRef<HTMLDivElement>(null);
  const { toast } = useToast();

  const {
    messages,
    isStreaming,
    error,
    sendMessage,
    stopStreaming,
    regenerateLastMessage,
  } = useChat({
    conversationId,
    model,
    onError: (error) => {
      toast({
        variant: 'destructive',
        title: 'Error',
        description: error.message,
      });
    },
  });

  // Auto-scroll to bottom on new messages
  useEffect(() => {
    if (scrollRef.current) {
      scrollRef.current.scrollTop = scrollRef.current.scrollHeight;
    }
  }, [messages]);

  const handleCopy = useCallback(
    (content: string) => {
      navigator.clipboard.writeText(content);
      toast({
        title: 'Copied',
        description: 'Message copied to clipboard',
      });
    },
    [toast]
  );

  return (
    <div className="flex h-full flex-col">
      {/* Header */}
      <ChatHeader
        conversationId={conversationId}
        model={model}
        messageCount={messages.length}
      />

      {/* Messages */}
      <ScrollArea
        ref={scrollRef}
        className="flex-1"
      >
        <div className="flex flex-col">
          {messages.length === 0 ? (
            <div className="flex h-full items-center justify-center p-8">
              <div className="text-center">
                <h2 className="text-2xl font-semibold">
                  How can I help you today?
                </h2>
                <p className="mt-2 text-muted-foreground">
                  Start a conversation by typing a message below.
                </p>
              </div>
            </div>
          ) : (
            messages.map((message, index) => (
              <ChatMessage
                key={message.id}
                message={message}
                isStreaming={isStreaming && index === messages.length - 1}
                onRegenerate={
                  index === messages.length - 1 ? regenerateLastMessage : undefined
                }
                onCopy={handleCopy}
              />
            ))
          )}
        </div>
      </ScrollArea>

      {/* Input */}
      <ChatInput
        onSend={sendMessage}
        onStop={stopStreaming}
        isStreaming={isStreaming}
        disabled={!!error}
      />
    </div>
  );
}
```

---

## API Client Configuration (MANDATORY)

```typescript
// =============================================================================
// lib/api-client.ts
// =============================================================================

import axios, { AxiosError, AxiosInstance, InternalAxiosRequestConfig } from 'axios';

const API_BASE_URL = import.meta.env.VITE_API_URL || 'http://localhost:8000';

// Create axios instance
export const apiClient: AxiosInstance = axios.create({
  baseURL: API_BASE_URL,
  timeout: 30000,
  headers: {
    'Content-Type': 'application/json',
  },
});

// Request interceptor
apiClient.interceptors.request.use(
  (config: InternalAxiosRequestConfig) => {
    const token = localStorage.getItem('token');
    if (token) {
      config.headers.Authorization = `Bearer ${token}`;
    }

    // Add request ID for tracing
    config.headers['X-Request-ID'] = crypto.randomUUID();

    return config;
  },
  (error: AxiosError) => {
    return Promise.reject(error);
  }
);

// Response interceptor
apiClient.interceptors.response.use(
  (response) => response,
  async (error: AxiosError) => {
    if (error.response?.status === 401) {
      // Handle token refresh or logout
      localStorage.removeItem('token');
      window.location.href = '/login';
    }

    return Promise.reject(error);
  }
);

// Type-safe API response
export interface ApiResponse<T> {
  success: boolean;
  data: T;
  message: string;
}

export interface ApiError {
  success: false;
  error: {
    code: string;
    message: string;
    details?: Record<string, unknown>;
  };
}
```

---

## TanStack Query Configuration (MANDATORY)

```typescript
// =============================================================================
// lib/query-client.ts
// =============================================================================

import { QueryClient } from '@tanstack/react-query';

export const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      staleTime: 1000 * 60 * 5, // 5 minutes
      gcTime: 1000 * 60 * 30, // 30 minutes (previously cacheTime)
      retry: 3,
      retryDelay: (attemptIndex) => Math.min(1000 * 2 ** attemptIndex, 30000),
      refetchOnWindowFocus: false,
      refetchOnReconnect: true,
    },
    mutations: {
      retry: 1,
    },
  },
});

// Query key factory pattern
export const queryKeys = {
  // Auth
  auth: {
    all: ['auth'] as const,
    user: () => [...queryKeys.auth.all, 'user'] as const,
    session: () => [...queryKeys.auth.all, 'session'] as const,
  },

  // Chat
  chat: {
    all: ['chat'] as const,
    conversations: () => [...queryKeys.chat.all, 'conversations'] as const,
    conversation: (id: string) => [...queryKeys.chat.conversations(), id] as const,
    messages: (conversationId: string) =>
      [...queryKeys.chat.all, 'messages', conversationId] as const,
  },

  // Market Analysis
  marketAnalysis: {
    all: ['market-analysis'] as const,
    reports: (filters?: object) =>
      [...queryKeys.marketAnalysis.all, 'reports', filters] as const,
    report: (id: string) => [...queryKeys.marketAnalysis.all, 'report', id] as const,
  },
};
```

---

## Global Providers Pattern (MANDATORY)

```typescript
// =============================================================================
// app/providers.tsx
// =============================================================================

import { ReactNode } from 'react';
import { QueryClientProvider } from '@tanstack/react-query';
import { ReactQueryDevtools } from '@tanstack/react-query-devtools';
import { ThemeProvider } from '@/components/theme-provider';
import { Toaster } from '@/components/ui/sonner';
import { queryClient } from '@/lib/query-client';

interface ProvidersProps {
  children: ReactNode;
}

export function Providers({ children }: ProvidersProps) {
  return (
    <QueryClientProvider client={queryClient}>
      <ThemeProvider
        attribute="class"
        defaultTheme="system"
        enableSystem
        disableTransitionOnChange
      >
        {children}
        <Toaster />
      </ThemeProvider>
      {import.meta.env.DEV && <ReactQueryDevtools initialIsOpen={false} />}
    </QueryClientProvider>
  );
}
```

---

## Form Handling Pattern (MANDATORY)

Use React Hook Form with Zod for all forms.

```typescript
// =============================================================================
// Example: Login Form
// =============================================================================

import { useForm } from 'react-hook-form';
import { zodResolver } from '@hookform/resolvers/zod';
import { z } from 'zod';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import {
  Form,
  FormControl,
  FormField,
  FormItem,
  FormLabel,
  FormMessage,
} from '@/components/ui/form';

// Schema definition
const loginSchema = z.object({
  email: z.string().email('Invalid email address'),
  password: z.string().min(8, 'Password must be at least 8 characters'),
});

type LoginFormValues = z.infer<typeof loginSchema>;

interface LoginFormProps {
  onSubmit: (values: LoginFormValues) => Promise<void>;
  isLoading?: boolean;
}

export function LoginForm({ onSubmit, isLoading }: LoginFormProps) {
  const form = useForm<LoginFormValues>({
    resolver: zodResolver(loginSchema),
    defaultValues: {
      email: '',
      password: '',
    },
  });

  return (
    <Form {...form}>
      <form onSubmit={form.handleSubmit(onSubmit)} className="space-y-4">
        <FormField
          control={form.control}
          name="email"
          render={({ field }) => (
            <FormItem>
              <FormLabel>Email</FormLabel>
              <FormControl>
                <Input
                  type="email"
                  placeholder="you@example.com"
                  autoComplete="email"
                  {...field}
                />
              </FormControl>
              <FormMessage />
            </FormItem>
          )}
        />

        <FormField
          control={form.control}
          name="password"
          render={({ field }) => (
            <FormItem>
              <FormLabel>Password</FormLabel>
              <FormControl>
                <Input
                  type="password"
                  placeholder="••••••••"
                  autoComplete="current-password"
                  {...field}
                />
              </FormControl>
              <FormMessage />
            </FormItem>
          )}
        />

        <Button type="submit" className="w-full" disabled={isLoading}>
          {isLoading ? 'Signing in...' : 'Sign in'}
        </Button>
      </form>
    </Form>
  );
}
```

---

## Accessibility Requirements (MANDATORY)

### WCAG 2.1 AA Compliance

All components MUST be accessible:

```typescript
// =============================================================================
// Accessibility Checklist
// =============================================================================

// 1. Semantic HTML
// GOOD: Use semantic elements
<button>Click me</button>
<nav aria-label="Main navigation">...</nav>
<main>...</main>
<article>...</article>

// BAD: Avoid div-soup
<div onClick={...}>Click me</div>

// 2. ARIA labels
// GOOD: Provide context
<button aria-label="Close dialog">
  <X className="h-4 w-4" />
</button>

// 3. Keyboard navigation
// All interactive elements must be keyboard accessible
<button
  onKeyDown={(e) => {
    if (e.key === 'Enter' || e.key === ' ') {
      handleClick();
    }
  }}
>
  Action
</button>

// 4. Focus management
// Use focus trap in modals
import { FocusTrap } from '@radix-ui/react-focus-trap';

// 5. Color contrast
// Use Tailwind's built-in accessible colors
// Minimum 4.5:1 for normal text, 3:1 for large text

// 6. Screen reader announcements
import { useAnnounce } from '@/hooks/use-announce';

const announce = useAnnounce();
announce('Message sent successfully', 'polite');

// 7. Skip links
<a
  href="#main-content"
  className="sr-only focus:not-sr-only focus:absolute focus:top-4 focus:left-4"
>
  Skip to main content
</a>
```

### Accessibility Testing

```bash
# Install axe-core for accessibility testing
npm install @axe-core/react

# In development, wrap your app
import React from 'react';
import ReactDOM from 'react-dom';

if (process.env.NODE_ENV === 'development') {
  import('@axe-core/react').then((axe) => {
    axe.default(React, ReactDOM, 1000);
  });
}
```

---

## Error Handling Pattern (MANDATORY)

```typescript
// =============================================================================
// components/common/error-boundary.tsx
// =============================================================================

import { Component, ReactNode } from 'react';
import { Button } from '@/components/ui/button';
import { AlertTriangle } from 'lucide-react';

interface Props {
  children: ReactNode;
  fallback?: ReactNode;
  onError?: (error: Error, errorInfo: React.ErrorInfo) => void;
}

interface State {
  hasError: boolean;
  error: Error | null;
}

export class ErrorBoundary extends Component<Props, State> {
  constructor(props: Props) {
    super(props);
    this.state = { hasError: false, error: null };
  }

  static getDerivedStateFromError(error: Error): State {
    return { hasError: true, error };
  }

  componentDidCatch(error: Error, errorInfo: React.ErrorInfo): void {
    console.error('Error caught by boundary:', error, errorInfo);
    this.props.onError?.(error, errorInfo);

    // Report to error tracking service (e.g., Sentry)
    if (import.meta.env.PROD) {
      // Sentry.captureException(error);
    }
  }

  handleReset = (): void => {
    this.setState({ hasError: false, error: null });
  };

  render(): ReactNode {
    if (this.state.hasError) {
      if (this.props.fallback) {
        return this.props.fallback;
      }

      return (
        <div className="flex min-h-[400px] flex-col items-center justify-center p-8">
          <AlertTriangle className="h-12 w-12 text-destructive" />
          <h2 className="mt-4 text-xl font-semibold">Something went wrong</h2>
          <p className="mt-2 text-center text-muted-foreground">
            {this.state.error?.message || 'An unexpected error occurred'}
          </p>
          <Button onClick={this.handleReset} className="mt-4">
            Try again
          </Button>
        </div>
      );
    }

    return this.props.children;
  }
}
```

---

## Theming Configuration (MANDATORY)

```css
/* =============================================================================
 * styles/globals.css
 * ============================================================================= */

@tailwind base;
@tailwind components;
@tailwind utilities;

@layer base {
  :root {
    --background: 0 0% 100%;
    --foreground: 0 0% 3.9%;
    --card: 0 0% 100%;
    --card-foreground: 0 0% 3.9%;
    --popover: 0 0% 100%;
    --popover-foreground: 0 0% 3.9%;
    --primary: 0 0% 9%;
    --primary-foreground: 0 0% 98%;
    --secondary: 0 0% 96.1%;
    --secondary-foreground: 0 0% 9%;
    --muted: 0 0% 96.1%;
    --muted-foreground: 0 0% 45.1%;
    --accent: 0 0% 96.1%;
    --accent-foreground: 0 0% 9%;
    --destructive: 0 84.2% 60.2%;
    --destructive-foreground: 0 0% 98%;
    --border: 0 0% 89.8%;
    --input: 0 0% 89.8%;
    --ring: 0 0% 3.9%;
    --radius: 0.5rem;

    /* Custom chat colors */
    --chat-user-bg: 0 0% 96%;
    --chat-assistant-bg: 0 0% 100%;
    --chat-code-bg: 0 0% 95%;
  }

  .dark {
    --background: 0 0% 3.9%;
    --foreground: 0 0% 98%;
    --card: 0 0% 3.9%;
    --card-foreground: 0 0% 98%;
    --popover: 0 0% 3.9%;
    --popover-foreground: 0 0% 98%;
    --primary: 0 0% 98%;
    --primary-foreground: 0 0% 9%;
    --secondary: 0 0% 14.9%;
    --secondary-foreground: 0 0% 98%;
    --muted: 0 0% 14.9%;
    --muted-foreground: 0 0% 63.9%;
    --accent: 0 0% 14.9%;
    --accent-foreground: 0 0% 98%;
    --destructive: 0 62.8% 30.6%;
    --destructive-foreground: 0 0% 98%;
    --border: 0 0% 14.9%;
    --input: 0 0% 14.9%;
    --ring: 0 0% 83.1%;

    /* Custom chat colors - dark mode */
    --chat-user-bg: 0 0% 8%;
    --chat-assistant-bg: 0 0% 6%;
    --chat-code-bg: 0 0% 12%;
  }
}

@layer base {
  * {
    @apply border-border;
  }
  body {
    @apply bg-background text-foreground;
  }
}

/* Custom utilities */
@layer utilities {
  .scrollbar-hide {
    -ms-overflow-style: none;
    scrollbar-width: none;
  }
  .scrollbar-hide::-webkit-scrollbar {
    display: none;
  }
}
```

---

## Environment Configuration (MANDATORY)

```typescript
// =============================================================================
// config/env.ts
// =============================================================================

import { z } from 'zod';

const envSchema = z.object({
  VITE_API_URL: z.string().url(),
  VITE_APP_NAME: z.string().default('Market Analyst'),
  VITE_SENTRY_DSN: z.string().optional(),
  VITE_ENABLE_ANALYTICS: z.coerce.boolean().default(false),
});

function validateEnv() {
  const parsed = envSchema.safeParse(import.meta.env);

  if (!parsed.success) {
    console.error('Invalid environment variables:', parsed.error.flatten().fieldErrors);
    throw new Error('Invalid environment variables');
  }

  return parsed.data;
}

export const env = validateEnv();
```

```env
# .env.example
VITE_API_URL=http://localhost:8000
VITE_APP_NAME=Market Analyst
VITE_SENTRY_DSN=
VITE_ENABLE_ANALYTICS=false
```

---

## Testing Patterns (MANDATORY)

### Unit Tests with Vitest

```typescript
// =============================================================================
// features/chat/hooks/use-chat.test.ts
// =============================================================================

import { describe, it, expect, vi, beforeEach } from 'vitest';
import { renderHook, act, waitFor } from '@testing-library/react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { useChat } from './use-chat';

const createWrapper = () => {
  const queryClient = new QueryClient({
    defaultOptions: {
      queries: { retry: false },
    },
  });
  return ({ children }: { children: React.ReactNode }) => (
    <QueryClientProvider client={queryClient}>{children}</QueryClientProvider>
  );
};

describe('useChat', () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it('should send a message and receive a response', async () => {
    const { result } = renderHook(() => useChat(), {
      wrapper: createWrapper(),
    });

    await act(async () => {
      await result.current.sendMessage('Hello');
    });

    await waitFor(() => {
      expect(result.current.messages).toHaveLength(2);
    });
  });

  it('should handle streaming responses', async () => {
    const { result } = renderHook(() => useChat(), {
      wrapper: createWrapper(),
    });

    await act(async () => {
      await result.current.sendMessage('Test streaming');
    });

    expect(result.current.isStreaming).toBe(true);

    await waitFor(() => {
      expect(result.current.isStreaming).toBe(false);
    });
  });
});
```

### Component Tests

```typescript
// =============================================================================
// features/chat/components/chat-message.test.tsx
// =============================================================================

import { describe, it, expect, vi } from 'vitest';
import { render, screen, fireEvent } from '@testing-library/react';
import { ChatMessage } from './chat-message';
import type { ChatMessage as ChatMessageType } from '../types/chat.types';

const mockMessage: ChatMessageType = {
  id: '1',
  conversationId: 'conv-1',
  role: 'assistant',
  content: 'Hello! How can I help you?',
  status: 'complete',
  createdAt: Date.now(),
  updatedAt: Date.now(),
};

describe('ChatMessage', () => {
  it('should render message content', () => {
    render(<ChatMessage message={mockMessage} />);

    expect(screen.getByText('Hello! How can I help you?')).toBeInTheDocument();
  });

  it('should show copy button on hover', async () => {
    const onCopy = vi.fn();
    render(<ChatMessage message={mockMessage} onCopy={onCopy} />);

    const copyButton = screen.getByLabelText('Copy message');
    fireEvent.click(copyButton);

    expect(onCopy).toHaveBeenCalledWith(mockMessage.content);
  });

  it('should display streaming indicator when streaming', () => {
    const streamingMessage = { ...mockMessage, status: 'streaming' as const };
    render(<ChatMessage message={streamingMessage} isStreaming />);

    // Check for cursor animation
    expect(screen.getByRole('article')).toContainHTML('animate-pulse');
  });
});
```

---

## Performance Optimization (MANDATORY)

### Code Splitting

```typescript
// =============================================================================
// Lazy loading routes
// =============================================================================

import { lazy, Suspense } from 'react';
import { Skeleton } from '@/components/ui/skeleton';

// Lazy load feature modules
const ChatPage = lazy(() => import('@/features/chat/pages/chat-page'));
const AnalysisPage = lazy(() => import('@/features/market-analysis/pages/analysis-page'));

// Loading fallback
function PageSkeleton() {
  return (
    <div className="space-y-4 p-8">
      <Skeleton className="h-8 w-1/4" />
      <Skeleton className="h-64 w-full" />
      <Skeleton className="h-32 w-full" />
    </div>
  );
}

// In routes
export const routes = [
  {
    path: '/chat',
    element: (
      <Suspense fallback={<PageSkeleton />}>
        <ChatPage />
      </Suspense>
    ),
  },
  {
    path: '/analysis',
    element: (
      <Suspense fallback={<PageSkeleton />}>
        <AnalysisPage />
      </Suspense>
    ),
  },
];
```

### Memoization

```typescript
// =============================================================================
// Use memo for expensive renders
// =============================================================================

import { memo, useMemo, useCallback } from 'react';

// Memoize components that receive objects/arrays
export const ChatMessageList = memo(function ChatMessageList({
  messages,
  onCopy,
}: Props) {
  return (
    <>
      {messages.map((message) => (
        <ChatMessage key={message.id} message={message} onCopy={onCopy} />
      ))}
    </>
  );
});

// Memoize expensive computations
function useFilteredMessages(messages: Message[], filter: string) {
  return useMemo(
    () => messages.filter((m) => m.content.includes(filter)),
    [messages, filter]
  );
}

// Memoize callbacks passed to children
function ParentComponent() {
  const handleCopy = useCallback((content: string) => {
    navigator.clipboard.writeText(content);
  }, []);

  return <ChatMessageList onCopy={handleCopy} />;
}
```

### Virtual Scrolling

```typescript
// =============================================================================
// Use virtual scrolling for long lists
// =============================================================================

import { useVirtualizer } from '@tanstack/react-virtual';
import { useRef } from 'react';

function VirtualMessageList({ messages }: { messages: Message[] }) {
  const parentRef = useRef<HTMLDivElement>(null);

  const virtualizer = useVirtualizer({
    count: messages.length,
    getScrollElement: () => parentRef.current,
    estimateSize: () => 100, // Estimated message height
    overscan: 5,
  });

  return (
    <div ref={parentRef} className="h-full overflow-auto">
      <div
        style={{
          height: `${virtualizer.getTotalSize()}px`,
          position: 'relative',
        }}
      >
        {virtualizer.getVirtualItems().map((virtualItem) => (
          <div
            key={virtualItem.key}
            style={{
              position: 'absolute',
              top: 0,
              left: 0,
              width: '100%',
              transform: `translateY(${virtualItem.start}px)`,
            }}
          >
            <ChatMessage message={messages[virtualItem.index]} />
          </div>
        ))}
      </div>
    </div>
  );
}
```

---

## Forbidden Behavior

Claude MUST NOT:

### Styling
- Use inline styles (`style={{}}`)
- Use CSS-in-JS (styled-components, emotion)
- Use raw CSS files per component
- Override shadcn/ui component internals
- Use `!important` in Tailwind

### TypeScript
- Use `any` type
- Use `// @ts-ignore` or `// @ts-nocheck`
- Skip prop type definitions
- Use type assertions (`as`) without validation

### State Management
- Use Redux for simple apps
- Store server data in Zustand
- Store form state in global stores
- Use Context for frequently changing values
- Create stores at module import time

### Components
- Use class components
- Create god components (>300 lines)
- Skip accessibility attributes
- Use div for interactive elements
- Handle events without keyboard support

### Performance
- Import entire icon libraries
- Skip React.memo for list items
- Use inline function definitions in render
- Skip code splitting for routes
- Fetch without caching (TanStack Query)

### File Organization
- Mix feature code with UI components
- Create circular dependencies
- Skip barrel files for features
- Use relative imports across features

### Forms
- Use uncontrolled inputs for complex forms
- Skip validation schemas
- Handle form state manually
- Mix form logic with UI logic

---

## Acceptance Criteria (Claude MUST Verify)

Before finishing work, Claude MUST ensure:

- [ ] `npm run build` succeeds without errors
- [ ] `npm run lint` passes with no errors
- [ ] `npm run type-check` passes with no errors
- [ ] All components have proper TypeScript types
- [ ] All interactive elements are keyboard accessible
- [ ] All images have alt text
- [ ] Forms have validation with error messages
- [ ] Loading states are handled
- [ ] Error states are handled
- [ ] Dark mode works correctly
- [ ] Mobile responsive design works
- [ ] No console errors in development
- [ ] No accessibility warnings from axe-core

---

## Quick Reference Commands

```bash
# Development
npm run dev              # Start dev server
npm run build            # Production build
npm run preview          # Preview production build

# Code Quality
npm run lint             # Run ESLint
npm run lint:fix         # Fix ESLint issues
npm run type-check       # TypeScript check
npm run format           # Format with Prettier

# Testing
npm run test             # Run tests
npm run test:coverage    # Run with coverage
npm run test:ui          # Open Vitest UI

# shadcn/ui
npx shadcn@latest add [component]  # Add component
npx shadcn@latest diff             # Check for updates
```

---

## Sources & References

- [shadcn/ui Components](https://ui.shadcn.com/docs/components)
- [shadcn/ui Best Practices](https://ui.shadcn.com/)
- [shadcn-chat](https://github.com/jakobhoeg/shadcn-chat) - Chat components
- [shadcn-chatbot-kit](https://github.com/Blazity/shadcn-chatbot-kit) - Chatbot components
- [@llamaindex/chat-ui](https://github.com/run-llama/chat-ui) - LLM chat components
- [React Folder Structure](https://www.robinwieruch.de/react-folder-structure/)
- [React Best Practices 2026](https://react-blueprint.dev/)

---

## Final Instruction

Claude: treat this file as **law**, not suggestions.

If you are unsure, ask for clarification before implementing.
If you partially implement a feature, that is a failure.

Build it cleanly. Build it once.
