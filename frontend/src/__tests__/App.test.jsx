import { render, screen } from '@testing-library/react';
import { vi } from 'vitest';
import App from '../App';

vi.mock('../api/client', () => ({
  apiClient: {
    get: vi.fn().mockImplementation((url) => {
      if (url.includes('/admin/public-stats')) {
        return Promise.resolve({
          data: {
            ideas_tested: 6,
            live_ideas: 2,
            verified_responses: 302,
            pledges_made: 54,
            approved_partners: 2,
          },
        });
      }
      if (url.includes('/plans')) {
        return Promise.resolve({
          data: {
            items: [
              {
                id: 1,
                code: 'basic',
                name: 'Basic',
                description: 'Starter plan',
                price_inr: 199,
                billing_days: 30,
                max_active_ideas: 1,
                max_variants: 2,
                features: { demand_score: true },
              },
            ],
          },
        });
      }
      return Promise.resolve({ data: { status: 'ok', database: 'connected' } });
    }),
  },
  getDeviceId: () => 'test-device',
  registerAuthFailureHandler: vi.fn(),
  extractErrorMessage: (e, fallback) => fallback,
}));

describe('App', () => {
  it('renders the editorial Idea2Proof landing page', async () => {
    render(<App />);
    expect(screen.getByText(/Prove it before you/i)).toBeInTheDocument();
    expect(await screen.findByText(/Simple monthly pricing in INR/i)).toBeInTheDocument();
  });
});
