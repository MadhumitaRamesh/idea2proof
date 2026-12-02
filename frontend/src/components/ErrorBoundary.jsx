import { Component } from 'react';
import { Button, Card } from './ui';

export class ErrorBoundary extends Component {
  constructor(props) {
    super(props);
    this.state = { hasError: false, message: '' };
  }

  static getDerivedStateFromError(error) {
    return {
      hasError: true,
      message: error?.message || 'An unexpected error occurred.',
    };
  }

  componentDidCatch(error, info) {
    if (import.meta.env.DEV) {
      console.error('ErrorBoundary caught error:', error, info);
    }
  }

  handleReset = () => {
    this.setState({ hasError: false, message: '' });
    window.location.href = '/';
  };

  render() {
    if (this.state.hasError) {
      return (
        <div className="min-h-screen bg-bg text-text flex items-center justify-center px-4 py-12">
          <Card className="max-w-lg w-full text-center space-y-4 p-8">
            <p className="nav-caps text-danger">Something went wrong</p>
            <h1 className="font-serif text-3xl">We hit an unexpected snag</h1>
            <p className="text-sm text-text-muted">{this.state.message}</p>
            <div className="flex justify-center gap-3 pt-2">
              <Button onClick={this.handleReset}>Return to home</Button>
              <Button variant="secondary" onClick={() => window.location.reload()}>
                Reload page
              </Button>
            </div>
          </Card>
        </div>
      );
    }
    return this.props.children;
  }
}
