import { Outlet } from 'react-router-dom'
import { ErrorBoundary } from '@/components/common/error-boundary'

export function RootLayout() {
  return (
    <div className="flex h-screen w-screen overflow-hidden bg-background">
      <ErrorBoundary>
        <Outlet />
      </ErrorBoundary>
    </div>
  )
}
