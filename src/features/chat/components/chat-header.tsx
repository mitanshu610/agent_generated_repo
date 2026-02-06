import { memo } from 'react'
import { cn } from '@/lib/utils'
import { Button } from '@/components/ui/button'
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/select'
import { Menu, Settings, Share, MoreVertical } from 'lucide-react'
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from '@/components/ui/dropdown-menu'
import { CHAT_CONFIG } from '@/config/constants'

interface ChatHeaderProps {
  conversationId?: string
  model?: string
  messageCount?: number
  onModelChange?: (model: string) => void
  onToggleSidebar?: () => void
  className?: string
}

export const ChatHeader = memo(function ChatHeader({
  model = CHAT_CONFIG.DEFAULT_MODEL,
  messageCount = 0,
  onModelChange,
  onToggleSidebar,
  className,
}: ChatHeaderProps) {
  return (
    <header
      className={cn(
        'flex h-14 items-center justify-between border-b bg-background px-4',
        className
      )}
    >
      <div className="flex items-center gap-2">
        {onToggleSidebar && (
          <Button
            variant="ghost"
            size="icon"
            onClick={onToggleSidebar}
            aria-label="Toggle sidebar"
          >
            <Menu className="h-5 w-5" />
          </Button>
        )}

        {/* Model selector */}
        <Select value={model} onValueChange={onModelChange}>
          <SelectTrigger className="w-[180px]" aria-label="Select model">
            <SelectValue placeholder="Select model" />
          </SelectTrigger>
          <SelectContent>
            {CHAT_CONFIG.MODELS.map((m) => (
              <SelectItem key={m.id} value={m.id}>
                {m.name}
              </SelectItem>
            ))}
          </SelectContent>
        </Select>

        {messageCount > 0 && (
          <span className="text-sm text-muted-foreground">
            {messageCount} messages
          </span>
        )}
      </div>

      <div className="flex items-center gap-1">
        <Button variant="ghost" size="icon" aria-label="Share conversation">
          <Share className="h-5 w-5" />
        </Button>
        <Button variant="ghost" size="icon" aria-label="Settings">
          <Settings className="h-5 w-5" />
        </Button>

        <DropdownMenu>
          <DropdownMenuTrigger asChild>
            <Button variant="ghost" size="icon" aria-label="More options">
              <MoreVertical className="h-5 w-5" />
            </Button>
          </DropdownMenuTrigger>
          <DropdownMenuContent align="end">
            <DropdownMenuItem>Export chat</DropdownMenuItem>
            <DropdownMenuItem>Copy all messages</DropdownMenuItem>
            <DropdownMenuSeparator />
            <DropdownMenuItem className="text-destructive">
              Delete conversation
            </DropdownMenuItem>
          </DropdownMenuContent>
        </DropdownMenu>
      </div>
    </header>
  )
})
