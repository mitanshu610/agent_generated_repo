import { lazy, Suspense } from 'react'
import { createBrowserRouter, Navigate } from 'react-router-dom'
import { RootLayout } from '@/components/layouts/root-layout'
import { ChatLayout } from '@/components/layouts/chat-layout'
import { LoadingSpinner } from '@/components/common/loading-spinner'
import { ErrorBoundary } from '@/components/common/error-boundary'

// Lazy load pages
const ChatPage = lazy(() => import('@/pages/chat-page'))
const SettingsPage = lazy(() => import('@/pages/settings-page'))

// Loading fallback
function PageLoading() {
  return (
    <div className="flex h-full items-center justify-center">
      <LoadingSpinner size="lg" />
    </div>
  )
}

export const router = createBrowserRouter([
  {
    path: '/',
    element: <RootLayout />,
    errorElement: <ErrorBoundary />,
    children: [
      {
        index: true,
        element: <Navigate to="/chat" replace />,
      },
      {
        path: 'chat',
        element: <ChatLayout />,
        children: [
          {
            index: true,
            element: (
              <Suspense fallback={<PageLoading />}>
                <ChatPage />
              </Suspense>
            ),
          },
          {
            path: ':conversationId',
            element: (
              <Suspense fallback={<PageLoading />}>
                <ChatPage />
              </Suspense>
            ),
          },
        ],
      },
      {
        path: 'settings',
        element: (
          <Suspense fallback={<PageLoading />}>
            <SettingsPage />
          </Suspense>
        ),
      },
    ],
  },
])
