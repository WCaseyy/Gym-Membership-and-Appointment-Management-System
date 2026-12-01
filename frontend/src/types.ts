export interface User {
  id: number
  username: string
  display_name: string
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
  session_id: number
  starts_at: string | null
  service_name: string | null
  attended_count: number
  absent_count: number
  recorded_count: number
  attendance_rate: number | null
}