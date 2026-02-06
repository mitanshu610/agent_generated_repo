import { useParams, useOutletContext } from 'react-router-dom'
import { ChatContainer } from '@/features/chat'
import { usePreferencesStore } from '@/stores'

interface ChatLayoutContext {
  toggleSidebar: () => void
}

export default function ChatPage() {
  const { conversationId } = useParams<{ conversationId: string }>()
  const { toggleSidebar } = useOutletContext<ChatLayoutContext>()
  const { defaultModel } = usePreferencesStore()

  return (
    <ChatContainer
      conversationId={conversationId}
      model={defaultModel}
      onToggleSidebar={toggleSidebar}
      className="h-full"
    />
  )
}
