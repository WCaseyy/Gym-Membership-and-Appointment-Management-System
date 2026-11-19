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
