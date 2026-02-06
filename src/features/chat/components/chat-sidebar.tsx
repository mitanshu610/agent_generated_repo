import { memo, useMemo } from 'react'
import { cn } from '@/lib/utils'
import { Button } from '@/components/ui/button'
import { ScrollArea } from '@/components/ui/scroll-area'
import { Separator } from '@/components/ui/separator'
import { Skeleton } from '@/components/ui/skeleton'
import { Plus, MessageSquare, Trash2, Settings } from 'lucide-react'
import type { Conversation } from '../types/chat.types'

interface ChatSidebarProps {
  conversations: Conversation[]
  activeConversationId: string | null
  isLoading?: boolean
  onNewChat: () => void
  onSelectConversation: (id: string) => void
  onDeleteConversation: (id: string) => void
  onOpenSettings?: () => void
  className?: string
}

export const ChatSidebar = memo(function ChatSidebar({
  conversations,
  activeConversationId,
  isLoading = false,
  onNewChat,
  onSelectConversation,
  onDeleteConversation,
  onOpenSettings,
  className,
}: ChatSidebarProps) {
  // Group conversations by date
  const groupedConversations = useMemo(() => {
    const today = new Date()
    today.setHours(0, 0, 0, 0)
    const yesterday = new Date(today)
    yesterday.setDate(yesterday.getDate() - 1)
    const weekAgo = new Date(today)
    weekAgo.setDate(weekAgo.getDate() - 7)

    const groups: { label: string; conversations: Conversation[] }[] = [
      { label: 'Today', conversations: [] },
      { label: 'Yesterday', conversations: [] },
      { label: 'Previous 7 Days', conversations: [] },
      { label: 'Older', conversations: [] },
    ]

    conversations.forEach((conv) => {
      const date = new Date(conv.updatedAt)
      if (date >= today) {
        groups[0].conversations.push(conv)
      } else if (date >= yesterday) {
        groups[1].conversations.push(conv)
      } else if (date >= weekAgo) {
        groups[2].conversations.push(conv)
      } else {
        groups[3].conversations.push(conv)
      }
    })

    return groups.filter((g) => g.conversations.length > 0)
  }, [conversations])

  return (
    <aside
      className={cn(
        'flex h-full w-[280px] flex-col border-r bg-muted/30',
        className
      )}
    >
      {/* Header */}
      <div className="flex items-center justify-between p-4">
        <h2 className="text-lg font-semibold">Chats</h2>
        <Button
          variant="outline"
          size="sm"
          onClick={onNewChat}
          className="gap-1"
          aria-label="New chat"
        >
          <Plus className="h-4 w-4" />
          New
        </Button>
      </div>

      <Separator />

      {/* Conversations list */}
      <ScrollArea className="flex-1">
        <div className="p-2">
          {isLoading ? (
            // Loading skeleton
            <div className="space-y-2">
              {Array.from({ length: 5 }).map((_, i) => (
                <Skeleton key={i} className="h-12 w-full" />
              ))}
            </div>
          ) : conversations.length === 0 ? (
            // Empty state
            <div className="flex flex-col items-center justify-center py-8 text-center">
              <MessageSquare className="h-12 w-12 text-muted-foreground/50" />
              <p className="mt-2 text-sm text-muted-foreground">
                No conversations yet
              </p>
              <Button
                variant="link"
                size="sm"
                onClick={onNewChat}
                className="mt-1"
              >
                Start a new chat
              </Button>
            </div>
          ) : (
            // Grouped conversations
            <div className="space-y-4">
              {groupedConversations.map((group) => (
                <div key={group.label}>
                  <h3 className="mb-2 px-2 text-xs font-medium text-muted-foreground">
                    {group.label}
                  </h3>
                  <div className="space-y-1">
                    {group.conversations.map((conv) => (
                      <div
                        key={conv.id}
                        className={cn(
                          'group flex items-center gap-2 rounded-lg px-2 py-2 transition-colors hover:bg-accent',
                          activeConversationId === conv.id && 'bg-accent'
                        )}
                      >
                        <button
                          onClick={() => onSelectConversation(conv.id)}
                          className="flex flex-1 items-center gap-2 overflow-hidden text-left"
                          aria-label={`Open conversation: ${conv.title}`}
                        >
                          <MessageSquare className="h-4 w-4 shrink-0 text-muted-foreground" />
                          <span className="truncate text-sm">{conv.title}</span>
                        </button>
                        <Button
                          variant="ghost"
                          size="icon"
                          className="h-7 w-7 shrink-0 opacity-0 transition-opacity group-hover:opacity-100"
                          onClick={(e) => {
                            e.stopPropagation()
                            onDeleteConversation(conv.id)
                          }}
                          aria-label={`Delete conversation: ${conv.title}`}
                        >
                          <Trash2 className="h-4 w-4 text-muted-foreground hover:text-destructive" />
                        </Button>
                      </div>
                    ))}
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      </ScrollArea>

      <Separator />

      {/* Footer */}
      <div className="p-4">
        {onOpenSettings && (
          <Button
            variant="ghost"
            className="w-full justify-start gap-2"
            onClick={onOpenSettings}
          >
            <Settings className="h-4 w-4" />
            Settings
          </Button>
        )}
      </div>
    </aside>
  )
})
