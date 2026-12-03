export interface AuthenticatedUser {
  id: string;
  email: string;
  created_at: string;
}

export interface AuthSession {
  user: AuthenticatedUser;
  csrf_token: string;
}
