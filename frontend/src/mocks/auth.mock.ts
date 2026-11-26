export type MockUser = {
  id: string
  username: string
  displayName: string
  email: string
  role: string
}

export const demoCredentials = {
  username: 'admin',
  password: '123456',
}

export const mockAdministrator: MockUser = {
  id: 'admin-001',
  username: 'admin',
  displayName: 'Quản trị viên',
  email: 'admin@faceattendance.vn',
  role: 'Quản trị viên hệ thống',
}

export function validateMockCredentials(username: string, password: string) {
  return username.trim() === demoCredentials.username && password === demoCredentials.password
}
