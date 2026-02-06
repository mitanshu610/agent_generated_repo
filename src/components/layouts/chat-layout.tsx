import { useState, useCallback } from 'react'
import { Outlet, useNavigate, useParams } from 'react-router-dom'
import { ChatSidebar, useConversations, useDeleteConversation } from '@/features/chat'
import { useUIStore } from '@/stores'
import { cn } from '@/lib/utils'

export function ChatLayout() {
  const navigate = useNavigate()
  const { conversationId } = useParams<{ conversationId: string }>()
  const { sidebarOpen, setSidebarOpen } = useUIStore()
  const [isDeleting, setIsDeleting] = useState(false)

  const { data: conversations = [], isLoading } = useConversations()
  const deleteConversation = useDeleteConversation()

  const handleNewChat = useCallback(() => {
    navigate('/chat')
  }, [navigate])

  const handleSelectConversation = useCallback(
    (id: string) => {
      navigate(`/chat/${id}`)
    },
    [navigate]
  )

  const handleDeleteConversation = useCallback(
    async (id: string) => {
      if (isDeleting) return
      setIsDeleting(true)
      try {
        await deleteConversation.mutateAsync(id)
        if (conversationId === id) {
          navigate('/chat')
        }
      } finally {
        setIsDeleting(false)
      }
    },
    [conversationId, deleteConversation, isDeleting, navigate]
  )

  const handleOpenSettings = useCallback(() => {
    navigate('/settings')
  }, [navigate])

  return (
    <div className="flex h-full w-full">
      {/* Sidebar */}
      <div
        className={cn(
          'transition-all duration-300',
          sidebarOpen ? 'w-[280px]' : 'w-0'
        )}
      >
        {sidebarOpen && (
          <ChatSidebar
            conversations={conversations}
            activeConversationId={conversationId || null}
            isLoading={isLoading}
            onNewChat={handleNewChat}
            onSelectConversation={handleSelectConversation}
            onDeleteConversation={handleDeleteConversation}
            onOpenSettings={handleOpenSettings}
          />
        )}
      </div>

      {/* Main content */}
      <main className="flex-1 overflow-hidden">
        <Outlet context={{ toggleSidebar: () => setSidebarOpen(!sidebarOpen) }} />
      </main>
    </div>
  )
}
