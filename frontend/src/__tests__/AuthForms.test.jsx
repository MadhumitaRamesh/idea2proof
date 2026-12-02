import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter } from 'react-router-dom';
import { vi } from 'vitest';
import { AuthProvider } from '../context/AuthContext';
import { ThemeProvider } from '../context/ThemeContext';
import { ToastProvider } from '../context/ToastContext';
import LoginPage from '../pages/LoginPage';
import SignupPage from '../pages/SignupPage';

vi.mock('../api/client', () => ({
  apiClient: {
    get: vi.fn().mockRejectedValue(new Error('unauth')),
    post: vi.fn().mockResolvedValue({ data: {} }),
  },
  getDeviceId: () => 'test-dev',
  registerAuthFailureHandler: vi.fn(),
  extractErrorMessage: (e, fb) => fb,
}));

function wrap(ui) {
  return render(
    <ThemeProvider>
      <ToastProvider>
        <AuthProvider>
          <MemoryRouter future={{ v7_startTransition: true, v7_relativeSplatPath: true }}>
            {ui}
          </MemoryRouter>
        </AuthProvider>
      </ToastProvider>
    </ThemeProvider>
  );
}

describe('Auth forms', () => {
  it('validates login email and password fields', async () => {
    const user = userEvent.setup();
    wrap(<LoginPage />);
    await user.click(screen.getByRole('button', { name: /sign in/i }));
    expect(await screen.findByText(/Enter a valid email address/i)).toBeInTheDocument();
  });

  it('shows partner organisation fields when Partner role is chosen', async () => {
    const user = userEvent.setup();
    wrap(<SignupPage />);
    expect(screen.queryByText(/Partner organisation details/i)).not.toBeInTheDocument();
    await user.click(screen.getByText(/Partner \(VC\/Inc\)/i));
    expect(screen.getByText(/Partner organisation details/i)).toBeInTheDocument();
  });
});
