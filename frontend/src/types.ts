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
