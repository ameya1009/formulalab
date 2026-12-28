import { expect, test } from '@playwright/test';

test('FormulaLab renders persistent research notice and candidate workspace', async ({ page }) => {
  await page.goto('http://localhost:5173');
  await expect(page.getByRole('alert')).toContainText('Research Support Only');
  await expect(page.getByRole('heading', { name: 'FormulaLab' })).toBeVisible();
  await expect(page.getByRole('button', { name: /Run Deterministic Search/i })).toBeVisible();
});
