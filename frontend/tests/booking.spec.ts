import { expect, test } from '@playwright/test'

test('member can log in, book, reload, cancel and log out using real APIs', async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 1100 })
  await page.goto('/login')
  await page.getByLabel('用户名', { exact: true }).fill('member')
  await page.getByLabel('密码', { exact: true }).fill('GymDemo123!')
  await page.getByRole('button', { name: '登录', exact: true }).click()
  await expect(page.getByRole('heading', { name: /你好，林同学/ })).toBeVisible()
  const card = page
    .locator('.session-card')
    .filter({ has: page.getByRole('button', { name: '预约课程', exact: true }) })
    .first()
  await expect(card).toBeVisible()
  await page.screenshot({ path: '../docs/screenshots/classes-desktop.png', animations: 'disabled' })
  await card.getByRole('button', { name: '预约课程', exact: true }).click()
  await page.getByRole('button', { name: '确认预约', exact: true }).click()
  await expect(page.getByText('预约成功，可在「我的预约」中查看。')).toBeVisible()
  await page.getByRole('link', { name: '查看我的预约' }).click()
  const row = page
    .locator('.booking-row')
    .filter({ has: page.getByRole('button', { name: '取消预约', exact: true }) })
    .first()
  await expect(row).toBeVisible()
  const bookingId = await row.getAttribute('data-booking-id')
  await page.reload()
  await expect(page.locator(`[data-booking-id="${bookingId}"]`)).toBeVisible()
  await page.screenshot({
    path: '../docs/screenshots/bookings-desktop.png',
    animations: 'disabled',
  })
  await page
    .locator(`[data-booking-id="${bookingId}"]`)
    .getByRole('button', { name: '取消预约', exact: true })
    .click()
  await page.getByRole('button', { name: '确认取消', exact: true }).click()
  await expect(
    page.locator(`[data-booking-id="${bookingId}"]`).getByText('已取消', { exact: true }),
  ).toBeVisible()
  await page.getByRole('button', { name: '退出登录' }).click()
  await expect(page).toHaveURL(/\/login$/)
})

test('mobile layout fits viewport and invalid login has useful feedback', async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 })
  await page.goto('/login')
  await page.getByLabel('用户名', { exact: true }).fill('member')
  await page.getByLabel('密码', { exact: true }).fill('wrong-password')
  await page.getByRole('button', { name: '登录', exact: true }).click()
  await expect(page.getByText('用户名或密码错误，或账户已停用。')).toBeVisible()
  await page.getByLabel('密码', { exact: true }).fill('GymDemo123!')
  await page.getByRole('button', { name: '登录', exact: true }).click()
  await expect(page.locator('.session-card').first()).toBeVisible()
  await page.getByRole('button', { name: '私教训练', exact: true }).click()
  await expect(
    page.locator('.session-card').first().getByRole('heading', { name: '一对一体能' }),
  ).toBeVisible()
  await expect(page.getByRole('button', { name: '已满员', exact: true }).first()).toBeDisabled()
  expect(
    await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth),
  ).toBeTruthy()
  await page.screenshot({ path: '../docs/screenshots/classes-mobile.png', animations: 'disabled' })
  await page
    .locator('.session-card')
    .first()
    .screenshot({ path: '../docs/screenshots/course-card.png', animations: 'disabled' })
  await page.getByRole('link', { name: '我的预约', exact: true }).click()
  await expect(page.getByRole('heading', { name: /我的预约/ })).toBeVisible()
  await expect(page.locator('.booking-panel .el-skeleton')).toBeHidden()
  await expect(page.locator('.booking-row, .booking-panel .el-empty').first()).toBeVisible()
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBeTruthy()
  await page.screenshot({ path: '../docs/screenshots/bookings-mobile.png', animations: 'disabled' })
})
