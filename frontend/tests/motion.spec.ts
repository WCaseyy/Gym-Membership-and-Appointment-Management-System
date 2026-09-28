import { expect, test, type Locator } from '@playwright/test'

async function moves(element: Locator) {
  const initial = await element.evaluate((el) => getComputedStyle(el).transform)
  await expect
    .poll(() => element.evaluate((el) => getComputedStyle(el).transform))
    .not.toBe(initial)
}

for (const preference of ['no-preference', 'reduce'] as const) {
  test(`home and login autoplay without controls: ${preference}`, async ({ page }) => {
    await page.emulateMedia({ reducedMotion: preference })
    for (const path of ['/', '/login']) {
      await page.goto(path)
      const object = page.locator('.kinetic-object')
      await expect(object).toBeVisible()
      await moves(object)
      await moves(page.locator('.kinetic-ring').first())
      await expect(object).toHaveCSS('animation-iteration-count', 'infinite')
      await expect(page.getByRole('button', { name: /播放动效|暂停动效/ })).toHaveCount(0)
    }
  })

  test(`member course banner autoplays on mobile: ${preference}`, async ({ page }) => {
    await page.setViewportSize({ width: 390, height: 844 })
    await page.emulateMedia({ reducedMotion: preference })
    await page.goto('/login')
    await page.getByLabel('用户名', { exact: true }).fill('member')
    await page.getByLabel('密码', { exact: true }).fill('GymDemo123!')
    await page.getByRole('button', { name: '登录', exact: true }).click()
    await expect(page).toHaveURL(/\/classes$/)
    const headline = page.locator('.banner-art > span')
    await moves(headline)
    await moves(page.locator('.banner-orbit').first())
    await expect(page.getByRole('button', { name: /播放动效|暂停动效/ })).toHaveCount(0)
    expect(
      await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth),
    ).toBeTruthy()
  })
}
