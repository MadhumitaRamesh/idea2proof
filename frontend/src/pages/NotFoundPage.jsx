import { Link } from 'react-router-dom';
import { ArrowLeft, Compass } from 'lucide-react';
import { Button, Card } from '../components/ui';
import { ThemeSwitcher } from '../context/ThemeContext';

export default function NotFoundPage() {
  return (
    <div className="min-h-screen bg-bg text-text flex flex-col items-center justify-center px-4 py-12">
      <div className="fixed top-4 right-4">
        <ThemeSwitcher compact />
      </div>
      <Card className="max-w-lg w-full text-center space-y-5 p-8">
        <p className="nav-caps text-accent">Error 404</p>
        <h1 className="font-serif text-4xl md:text-5xl">This page has not been built yet.</h1>
        <p className="text-sm text-text-muted leading-relaxed">
          The link you followed may be outdated or mistyped. Return home or browse live Indian
          product ideas in Explore.
        </p>
        <div className="flex flex-wrap justify-center gap-3 pt-2">
          <Link to="/">
            <Button>
              <ArrowLeft className="h-4 w-4" /> Back to home
            </Button>
          </Link>
          <Link to="/explore">
            <Button variant="secondary">
              <Compass className="h-4 w-4" /> Explore ideas
            </Button>
          </Link>
        </div>
      </Card>
    </div>
  );
}
