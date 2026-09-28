import { expect, test } from '@playwright/test'

test('public homepage and login navigation', async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 1000 })
  await page.goto('/')
  await expect(page.getByRole('heading', { name: /动起来。/ })).toBeVisible()
  await expect(page.getByRole('button', { name: /播放动效|暂停动效/ })).toHaveCount(0)
  await page.screenshot({
    path: '../docs/screenshots/home-desktop.png',
    fullPage: true,
    animations: 'disabled',
  })
  await page.getByRole('link', { name: '会员登录' }).click()
  await expect(page).toHaveURL(/\/login$/)
  await page.screenshot({ path: '../docs/screenshots/login-desktop.png', animations: 'disabled' })
  await page.getByRole('link', { name: '返回首页' }).click()
  await expect(page).toHaveURL(/\/$/)
})

test('public pages fit mobile and scenes autoplay with reduced motion', async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 })
  await page.emulateMedia({ reducedMotion: 'reduce' })
  await page.goto('/')
  await expect(page.getByRole('heading', { name: /动起来。/ })).toBeVisible()
  expect(
    await page.locator('.kinetic-object').evaluate((el) => getComputedStyle(el).animationName),
  ).toBe('levitate')
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBeTruthy()
  await page.screenshot({
    path: '../docs/screenshots/home-mobile.png',
    fullPage: true,
    animations: 'disabled',
  })
  await page.getByRole('link', { name: '会员登录' }).click()
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBeTruthy()
  await page.screenshot({
    path: '../docs/screenshots/login-mobile.png',
    fullPage: true,
    animations: 'disabled',
  })
})
