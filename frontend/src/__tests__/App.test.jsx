import { render, screen } from '@testing-library/react';
import { vi } from 'vitest';
import App from '../App';

vi.mock('../api/client', () => ({
  apiClient: {
    get: vi.fn().mockResolvedValue({ data: { status: 'ok', database: 'connected' } }),
  },
  getDeviceId: () => 'test-device',
  extractErrorMessage: (e, fallback) => fallback,
}));

describe('App', () => {
  it('renders the Idea2Proof headline', async () => {
    render(<App />);
    expect(screen.getByText(/Prove it before you/i)).toBeInTheDocument();
  });
});
