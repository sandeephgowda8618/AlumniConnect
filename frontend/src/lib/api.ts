import {
  RoleCode, User, StudentProfile, MentorProfile, RecommendedMentor,
  MentorshipRequest, MentorAllocation, AvailabilitySlot,
  Booking, MentorshipSession, MentorReview, SessionFeedback, NotificationItem,
  PlatformOverviewStats, FunnelReport, Skill, MentorshipDomain,
  Department, Company, StudentProfileUpdate, MentorProfileUpdate,
  AdminUser, AuditLogItem, RegisterStudentInput, RegisterMentorInput,
  RecommendationFilters,
  SessionOutcomeInput, SkillDemandSupplyItem, MentorCapacityReportItem,
  MentorRatingReportItem, CancellationRatesReport, DomainRequestsReportItem
} from '../types';

const API_BASE = (typeof window !== 'undefined')
  ? (process.env.NEXT_PUBLIC_API_URL && !process.env.NEXT_PUBLIC_API_URL.includes('localhost:8000') ? process.env.NEXT_PUBLIC_API_URL : '/api/v1')
  : (process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000/api/v1');

class ApiClient {
  public getToken(): string | null {
    if (typeof window === 'undefined') return null;
    const token = localStorage.getItem('ac_token');
    if (!token || token === 'undefined' || token === 'null') return null;
    return token;
  }

  public setToken(token: string) {
    if (typeof window !== 'undefined') {
      localStorage.setItem('ac_token', token);
    }
  }

  public clearAuth() {
    if (typeof window !== 'undefined') {
      localStorage.removeItem('ac_token');
      localStorage.removeItem('ac_user');
      window.dispatchEvent(new Event('auth-change'));
    }
  }

  public isAuthenticated(): boolean {
    const token = this.getToken();
    if (!token) return false;
    try {
      const parts = token.split('.');
      if (parts.length === 3) {
        const payload = JSON.parse(atob(parts[1]));
        if (payload.exp && Date.now() >= payload.exp * 1000) {
          this.clearAuth();
          return false;
        }
      }
      return true;
    } catch {
      return false;
    }
  }

  public getStoredUser(): User | null {
    if (typeof window === 'undefined') return null;
    if (!this.isAuthenticated()) {
      return null;
    }
    const str = localStorage.getItem('ac_user');
    if (!str || str === 'undefined' || str === 'null') return null;
    try {
      const user = JSON.parse(str);
      if (!user || !user.user_id || !user.role) return null;
      return user;
    } catch {
      return null;
    }
  }

  /** Unlike getStoredUser this only reads, so it is safe to call while rendering. */
  public getStoredRole(): RoleCode | null {
    try {
      return this.getToken() ? JSON.parse(localStorage.getItem('ac_user') || 'null')?.role ?? null : null;
    } catch {
      return null;
    }
  }

  public setStoredUser(user: User) {
    if (typeof window !== 'undefined') {
      localStorage.setItem('ac_user', JSON.stringify(user));
      window.dispatchEvent(new Event('auth-change'));
    }
  }

  private async request<T>(endpoint: string, options: RequestInit = {}): Promise<T> {
    const token = this.getToken();
    const headers: Record<string, string> = {
      'Content-Type': 'application/json',
      ...(options.headers as Record<string, string> || {}),
    };

    if (token) {
      headers['Authorization'] = `Bearer ${token}`;
    }

    const res = await fetch(`${API_BASE}${endpoint}`, {
      ...options,
      headers,
    });

    if (res.status === 401 && !endpoint.startsWith('/auth/login')) {
      this.clearAuth();
      if (typeof window !== 'undefined' && 
          !window.location.pathname.includes('/login') && 
          !window.location.pathname.includes('/register') && 
          !window.location.pathname.includes('/student/mentors') && 
          window.location.pathname !== '/') {
        window.location.href = '/login';
      }
      throw new Error('Unauthorized or session expired');
    }

    if (!res.ok) {
      let detail = `Request failed with status ${res.status}`;
      try {
        const errJson = await res.json();
        // 422 responses carry a list of { loc, msg }, one per invalid field.
        detail = Array.isArray(errJson.detail)
          ? errJson.detail
              .map((e: { loc: (string | number)[]; msg: string }) => `${e.loc.at(-1)}: ${e.msg}`)
              .join('. ')
          : errJson.detail || detail;
      } catch {}
      throw new Error(detail);
    }

    if (res.status === 204) return undefined as T;
    return res.json();
  }

  // --- Auth ---
  async login(email: string, password: string):Promise<User> {
    const res = await this.request<User>('/auth/login', {
      method: 'POST',
      body: JSON.stringify({ email, password }),
    });
    if (res.access_token) {
      this.setToken(res.access_token);
      this.setStoredUser(res);
    }
    return res;
  }

  async getCurrentUser(): Promise<{ user_id: number; role_id: number; role_code: string; email: string; display_name: string; account_status: string }> {
    return this.request('/auth/me');
  }

  async registerStudent(data: RegisterStudentInput): Promise<User> {
    const res = await this.request<User>('/auth/register/student', {
      method: 'POST',
      body: JSON.stringify(data),
    });
    if (res.access_token) {
      this.setToken(res.access_token);
      this.setStoredUser(res);
    }
    return res;
  }

  async registerMentor(data: RegisterMentorInput): Promise<User> {
    const res = await this.request<User>('/auth/register/mentor', {
      method: 'POST',
      body: JSON.stringify(data),
    });
    if (res.access_token) {
      this.setToken(res.access_token);
      this.setStoredUser(res);
    }
    return res;
  }

  // --- Catalogues ---
  async getSkills(): Promise<Skill[]> {
    return this.request<Skill[]>('/catalogues/skills');
  }

  async getDomains(): Promise<MentorshipDomain[]> {
    return this.request<MentorshipDomain[]>('/catalogues/domains');
  }

  async getDepartments(): Promise<Department[]> {
    return this.request<Department[]>('/catalogues/departments');
  }

  async getCompanies(): Promise<Company[]> {
    return this.request<Company[]>('/catalogues/companies');
  }

  // --- Student Portal ---
  async getStudentProfile(): Promise<StudentProfile> {
    return this.request<StudentProfile>('/students/profile');
  }

  async updateStudentProfile(data: StudentProfileUpdate): Promise<StudentProfile> {
    return this.request<StudentProfile>('/students/profile', {
      method: 'PUT',
      body: JSON.stringify(data),
    });
  }

  async syncStudentSkillsAndDomains(data: {
    skills: { skill_id: number; proficiency_level?: string; years_experience?: number }[];
    domains: { domain_id: number; priority_order?: number; interest_notes?: string }[];
  }): Promise<StudentProfile> {
    return this.request<StudentProfile>('/students/skills-and-domains', {
      method: 'PUT',
      body: JSON.stringify(data),
    });
  }

  async addStudentSkill(data: {
    skill_id: number;
    proficiency_level: string;
    years_experience?: number;
  }): Promise<any> {
    return this.request('/students/skills', {
      method: 'POST',
      body: JSON.stringify(data),
    });
  }

  async removeStudentSkill(skillId: number): Promise<void> {
    return this.request(`/students/skills/${skillId}`, {
      method: 'DELETE',
    });
  }

  async addStudentDomain(data: {
    domain_id: number;
    priority_order: number;
    interest_notes?: string;
  }): Promise<any> {
    return this.request('/students/domains', {
      method: 'POST',
      body: JSON.stringify(data),
    });
  }

  async removeStudentDomain(domainId: number): Promise<void> {
    return this.request(`/students/domains/${domainId}`, {
      method: 'DELETE',
    });
  }

  async cancelStudentRequest(requestId: number): Promise<MentorshipRequest> {
    return this.request<MentorshipRequest>(`/requests/${requestId}/cancel`, { method: 'POST' });
  }

  async discoverRecommendations(filters: RecommendationFilters = {}): Promise<{ results: RecommendedMentor[] }> {
    return this.request<{ results: RecommendedMentor[] }>('/recommendations/discover', {
      method: 'POST',
      body: JSON.stringify(filters),
    });
  }

  async submitMentorshipRequest(data: {
    mentor_user_id: number;
    domain_id: number;
    request_message: string;
    career_goal_snapshot?: string;
    idempotency_key?: string;
  }): Promise<MentorshipRequest> {
    return this.request<MentorshipRequest>('/requests', {
      method: 'POST',
      body: JSON.stringify(data),
    });
  }

  async getStudentRequests(): Promise<MentorshipRequest[]> {
    return this.request<MentorshipRequest[]>('/requests/student');
  }

  async getStudentAllocations(): Promise<MentorAllocation[]> {
    return this.request<MentorAllocation[]>('/allocations/student');
  }

  async getMentorAllocations(): Promise<MentorAllocation[]> {
    return this.request<MentorAllocation[]>('/allocations/mentor');
  }

  async getStudentBookings(): Promise<Booking[]> {
    return this.request<Booking[]>('/bookings/student');
  }

  async getMentorBookings(): Promise<Booking[]> {
    return this.request<Booking[]>('/bookings/mentor');
  }

  async getStudentSessions(): Promise<MentorshipSession[]> {
    return this.request<MentorshipSession[]>('/sessions/student');
  }

  // --- Mentor Portal ---
  async getMentorProfile(): Promise<MentorProfile> {
    return this.request<MentorProfile>('/mentors/profile');
  }

  async updateMentorProfile(data: MentorProfileUpdate): Promise<MentorProfile> {
    return this.request<MentorProfile>('/mentors/profile', {
      method: 'PUT',
      body: JSON.stringify(data),
    });
  }

  async getMentorDirectory(filters: { domain_id?: number; skill_id?: number; company_id?: number; min_years?: number } = {}): Promise<MentorProfile[]> {
    const query = new URLSearchParams();
    Object.entries(filters).forEach(([key, value]) => {
      if (value !== undefined) query.set(key, String(value));
    });
    return this.request<MentorProfile[]>(`/mentors/directory${query.toString() ? `?${query}` : ''}`);
  }

  async getMentor(mentorId: number): Promise<MentorProfile> {
    return this.request<MentorProfile>(`/mentors/${mentorId}`);
  }

  async addMentorSkill(data: { skill_id: number; proficiency_level: string; years_experience?: number }): Promise<unknown> {
    return this.request('/mentors/skills', { method: 'POST', body: JSON.stringify(data) });
  }

  async removeMentorSkill(skillId: number): Promise<void> {
    return this.request(`/mentors/skills/${skillId}`, { method: 'DELETE' });
  }

  async addMentorDomain(data: { domain_id: number; expertise_level: string; years_experience?: number; is_primary?: boolean }): Promise<unknown> {
    return this.request('/mentors/domains', { method: 'POST', body: JSON.stringify(data) });
  }

  async removeMentorDomain(domainId: number): Promise<void> {
    return this.request(`/mentors/domains/${domainId}`, { method: 'DELETE' });
  }

  async getMentorInbox(): Promise<MentorshipRequest[]> {
    return this.request<MentorshipRequest[]>('/requests/mentor/inbox');
  }

  async acceptRequest(requestId: number): Promise<MentorAllocation> {
    return this.request<MentorAllocation>(`/requests/${requestId}/accept`, {
      method: 'POST',
    });
  }

  async getMentorRequestHistory(): Promise<MentorshipRequest[]> {
    return this.request<MentorshipRequest[]>('/requests/mentor/history');
  }

  async rejectRequest(requestId: number, reason: string): Promise<MentorshipRequest> {
    return this.request<MentorshipRequest>(`/requests/${requestId}/reject`, {
      method: 'POST',
      body: JSON.stringify({ decision: 'REJECT', decision_reason: reason }),
    });
  }

  async getMentorSlots(): Promise<AvailabilitySlot[]> {
    return this.request<AvailabilitySlot[]>('/availability/mentor');
  }

  async getOpenSlotsForMentor(mentorId: number): Promise<AvailabilitySlot[]> {
    return this.request<AvailabilitySlot[]>(`/availability/mentor/${mentorId}/open`);
  }

  async publishAvailabilitySlot(data: { starts_at: string; ends_at: string }): Promise<AvailabilitySlot> {
    return this.request<AvailabilitySlot>('/availability', {
      method: 'POST',
      body: JSON.stringify(data),
    });
  }

  async withdrawAvailabilitySlot(availabilityId: number): Promise<void> {
    return this.request(`/availability/${availabilityId}`, { method: 'DELETE' });
  }

  async getMentorSessions(): Promise<MentorshipSession[]> {
    return this.request<MentorshipSession[]>('/sessions/mentor');
  }

  async getSession(sessionId: number): Promise<MentorshipSession> {
    return this.request<MentorshipSession>(`/sessions/${sessionId}`);
  }

  async recordSessionOutcome(sessionId: number, data: SessionOutcomeInput): Promise<MentorshipSession> {
    return this.request<MentorshipSession>(`/sessions/${sessionId}/outcome`, {
      method: 'POST',
      body: JSON.stringify(data),
    });
  }

  // --- Bookings & Reviews ---
  async createBooking(data: {
    availability_id: number;
    allocation_id: number;
    booking_type: 'MENTORSHIP' | 'MOCK_INTERVIEW';
    idempotency_key?: string;
  }): Promise<Booking> {
    return this.request<Booking>('/bookings', {
      method: 'POST',
      body: JSON.stringify({
        ...data,
        idempotency_key: data.idempotency_key || `idem-${Date.now()}-${data.availability_id}`,
      }),
    });
  }

  async cancelBooking(bookingId: number, reason: string): Promise<Booking> {
    return this.request<Booking>(`/bookings/${bookingId}/cancel`, {
      method: 'POST',
      body: JSON.stringify({ reason }),
    });
  }

  async submitMentorReview(data: {
    session_id: number;
    rating: number;
    review_text?: string;
  }): Promise<MentorReview> {
    return this.request<MentorReview>('/reviews/mentor-review', {
      method: 'POST',
      body: JSON.stringify(data),
    });
  }

  async submitSessionFeedback(data: {
    session_id: number;
    communication_rating?: number;
    helpfulness_rating?: number;
    technical_preparation_rating?: number;
    comments?: string;
  }): Promise<SessionFeedback> {
    return this.request<SessionFeedback>('/reviews/feedback', { method: 'POST', body: JSON.stringify(data) });
  }

  async getMentorReviews(mentorId: number): Promise<MentorReview[]> {
    return this.request<MentorReview[]>(`/reviews/mentor/${mentorId}`);
  }

  // --- Notifications ---
  async getNotifications(unreadOnly: boolean = false): Promise<NotificationItem[]> {
    return this.request<NotificationItem[]>(`/notifications/?unread_only=${unreadOnly}`);
  }

  async markAllNotificationsRead(): Promise<{ marked_read: number }> {
    return this.request<{ marked_read: number }>('/notifications/read-all', { method: 'POST' });
  }

  async markNotificationRead(notificationId: number): Promise<void> {
    await this.request(`/notifications/${notificationId}/read`, { method: 'POST' });
  }

  // --- Admin Analytics ---
  async getPlatformOverview(): Promise<PlatformOverviewStats> {
    return this.request<PlatformOverviewStats>('/analytics/overview');
  }

  async getFunnelReport(): Promise<FunnelReport> {
    return this.request<FunnelReport>('/analytics/funnel');
  }

  async getCapacityReport(): Promise<MentorCapacityReportItem[]> {
    return this.request<MentorCapacityReportItem[]>('/analytics/capacity-utilization');
  }

  async getDemandSupply(): Promise<SkillDemandSupplyItem[]> {
    return this.request<SkillDemandSupplyItem[]>('/analytics/demand-supply');
  }

  async getAdminUsers(filters: { role?: string; status_filter?: string } = {}): Promise<AdminUser[]> {
    const query = new URLSearchParams();
    Object.entries(filters).forEach(([key, value]) => {
      if (value) query.set(key, value);
    });
    return this.request<AdminUser[]>(`/admin/users${query.toString() ? `?${query}` : ''}`);
  }

  async updateAdminUserStatus(userId: number, new_status: string, reason?: string): Promise<{ user_id: number; new_status: string }> {
    return this.request(`/admin/users/${userId}/status`, { method: 'POST', body: JSON.stringify({ new_status, reason }) });
  }

  async addSkillCatalogue(data: { skill_name: string; category?: string; description?: string }): Promise<{ skill_id: number; skill_name: string }> {
    return this.request('/admin/catalogues/skills', { method: 'POST', body: JSON.stringify(data) });
  }

  async addDomainCatalogue(data: { domain_name: string; description?: string }): Promise<{ domain_id: number; domain_name: string }> {
    return this.request('/admin/catalogues/domains', { method: 'POST', body: JSON.stringify(data) });
  }

  async getAuditLogs(filters: { limit?: number; entity_type?: string } = {}): Promise<AuditLogItem[]> {
    const query = new URLSearchParams();
    Object.entries(filters).forEach(([key, value]) => {
      if (value !== undefined) query.set(key, String(value));
    });
    return this.request<AuditLogItem[]>(`/admin/audit-logs${query.toString() ? `?${query}` : ''}`);
  }

  async getMentorRatings(filters: { min_reviews?: number; limit?: number } = {}): Promise<MentorRatingReportItem[]> {
    const query = new URLSearchParams();
    Object.entries(filters).forEach(([key, value]) => {
      if (value !== undefined) query.set(key, String(value));
    });
    return this.request<MentorRatingReportItem[]>(`/analytics/mentor-ratings${query.toString() ? `?${query}` : ''}`);
  }

  async getCancellationRates(): Promise<CancellationRatesReport> {
    return this.request<CancellationRatesReport>('/analytics/cancellation-rates');
  }

  async getDomainRequests(): Promise<DomainRequestsReportItem[]> {
    return this.request<DomainRequestsReportItem[]>('/analytics/domain-requests');
  }
}

export const api = new ApiClient();

