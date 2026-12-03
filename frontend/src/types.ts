export interface User {
  id: number
  username: string
  display_name: string
  email: string
  role: 'member' | 'trainer' | 'admin'
  is_staff: boolean
}
export interface Service {
  id: number
  name: string
  kind: 'group' | 'personal'
  description: string
  level: string
}
export interface Session {
  id: number
  service: Service
  trainer_name: string
  room_name: string
  starts_at: string
  ends_at: string
  capacity: number
  confirmed_count: number
  remaining: number
  status: 'published' | 'cancelled'
  my_booking_id: number | null
}
export interface Booking {
  id: number
  status: 'confirmed' | 'cancelled'
  created_at: string
  previous: number | null
  cancel_reason: '' | 'member' | 'session' | 'reschedule'
  cancelled_at: string | null
  member_name: string
  session: Session
}
export interface Page<T> {
  count: number
  next: string | null
  previous: string | null
  results: T[]
}
export interface TrainerSession {
  id: number
  service_name: string
  room_name: string
  starts_at: string
  ends_at: string
  status: 'published' | 'cancelled'
  reserved_count: number
  unrecorded_count: number
  recorded_count: number
}
export type AttendanceStatus = 'unrecorded' | 'attended' | 'absent'
export interface RosterItem {
  booking_id: number
  member_id: number
  member_name: string
  is_valid: boolean
  attendance_status: AttendanceStatus
}
export interface SessionRoster {
  session_id: number
  session_status: 'published' | 'cancelled'
  starts_at: string
  roster: RosterItem[]
}
export interface AttendanceRecord {
  id: number
  booking: number
  status: 'attended' | 'absent'
  member_name: string
  service_name: string
  operator: number
  operated_at: string
  corrected_by: number | null
  corrected_at: string | null
}

export interface Membership {
  id: number
  plan: {
    id: number
    name: string
    duration_days: number
    description: string
    services: Service[]
  }
  starts_at: string
  ends_at: string
  status: 'active' | 'revoked'
  effective_status: 'current' | 'future' | 'expired' | 'revoked'
  renewed_from: number | null
  created_at: string
  revoked_at: string | null
  revocation_reason: string
}

export interface SessionReportItem {
  session_id: number
  starts_at: string | null
  service_name: string | null
  trainer_name: string | null
  room_name: string | null
  capacity: number
  expected_count: number
  cancelled_count: number
  fill_rate: number | null
  cancel_rate: number | null
  status: string
}

export interface TrainerWorkloadItem {
  trainer_id: number
  trainer_name: string
  session_count: number
  planned_hours: number
}

export interface AttendanceReportItem {
  room_name: string
  session_id: number
  starts_at: string | null
  service_name: string | null
  attended_count: number
  absent_count: number
  unrecorded_count: number
  recorded_count: number
  attendance_rate: number | null
}
