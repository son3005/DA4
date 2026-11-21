import { Component, type ErrorInfo, type ReactNode } from 'react';
import { AlertTriangle, RefreshCw } from 'lucide-react';

interface Props {
  children: ReactNode;
  fallback?: ReactNode;
}

interface State {
  hasError: boolean;
  error: Error | null;
}

export class ErrorBoundary extends Component<Props, State> {
  public state: State = {
    hasError: false,
    error: null,
  };

  public static getDerivedStateFromError(error: Error): State {
    return { hasError: true, error };
  }

  public componentDidCatch(error: Error, errorInfo: ErrorInfo) {
    console.error('Uncaught error in React component tree:', error, errorInfo);
  }

  private handleReload = () => {
    window.location.reload();
  };

  private handleReset = () => {
    this.setState({ hasError: false, error: null });
  };

  public render() {
    if (this.state.hasError) {
      if (this.props.fallback) {
        return this.props.fallback;
      }

      return (
        <div className="min-h-screen bg-canvas flex items-center justify-center p-6 font-sans">
          <div className="max-w-md w-full bg-surface rounded-card shadow-card border border-ink/10 p-8 text-center">
            <div className="w-16 h-16 bg-coral/10 text-coral rounded-pill flex items-center justify-center mx-auto mb-5 border border-coral/20">
              <AlertTriangle className="w-8 h-8" />
            </div>

            <h1 className="text-xl font-bold text-ink mb-2">
              Đã xảy ra lỗi giao diện
            </h1>
            <p className="text-sm text-ink/70 mb-6 leading-relaxed">
              Ứng dụng gặp sự cố không mong muốn trong quá trình kết xuất. Bạn có thể thử tải lại hoặc quay về trang trước.
            </p>

            {this.state.error?.message && (
              <div className="mb-6 p-3 bg-canvas rounded-field text-left overflow-auto max-h-32 text-xs mono text-ink/80 border border-ink/10">
                {this.state.error.message}
              </div>
            )}

            <div className="flex gap-3 justify-center">
              <button
                type="button"
                onClick={this.handleReset}
                className="px-4 py-2 text-sm font-medium text-ink bg-canvas hover:bg-ink/5 rounded-field transition-colors"
              >
                Thử lại
              </button>
              <button
                type="button"
                onClick={this.handleReload}
                className="inline-flex items-center px-4 py-2 text-sm font-medium text-white bg-teal hover:bg-teal/90 rounded-field shadow-sm transition-colors"
              >
                <RefreshCw className="w-4 h-4 mr-2" />
                Tải lại trang
              </button>
            </div>
          </div>
        </div>
      );
    }

    return this.props.children;
  }
}

export default ErrorBoundary;
