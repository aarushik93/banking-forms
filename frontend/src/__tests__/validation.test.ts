import { describe, expect, it } from 'vitest'

import {
  RESIDENTIAL_ADDRESS_REQUIRED,
  addressSchema,
  bankSchema,
  investmentSchema,
  personalSchema,
} from '../validation'

const validPersonal = {
  title: 'Ms',
  first_name: 'Jane',
  last_name: 'Smith',
  date_of_birth: '1990-04-12',
  email: 'jane@example.com',
  phone: '+61 412 345 678',
}

function dobForAge(age: number): string {
  const d = new Date()
  d.setFullYear(d.getFullYear() - age)
  return d.toISOString().slice(0, 10)
}

describe('personalSchema', () => {
  it('accepts a valid adult applicant', () => {
    expect(personalSchema.safeParse(validPersonal).success).toBe(true)
  })

  it('rejects applicants under 18', () => {
    const result = personalSchema.safeParse({
      ...validPersonal,
      date_of_birth: dobForAge(17),
    })
    expect(result.success).toBe(false)
  })

  it('rejects an invalid email', () => {
    expect(personalSchema.safeParse({ ...validPersonal, email: 'not-an-email' }).success).toBe(
      false,
    )
  })
})

describe('bankSchema', () => {
  const base = {
    account_holder_name: 'Jane Smith',
    bsb: '062000',
    account_number: '12345678',
  }

  it('accepts plain and formatted BSBs', () => {
    expect(bankSchema.safeParse(base).success).toBe(true)
    expect(bankSchema.safeParse({ ...base, bsb: '062-000' }).success).toBe(true)
  })

  it('rejects malformed BSBs and account numbers', () => {
    expect(bankSchema.safeParse({ ...base, bsb: '06200' }).success).toBe(false)
    expect(bankSchema.safeParse({ ...base, account_number: '1234' }).success).toBe(false)
  })
})

describe('investmentSchema', () => {
  const base = {
    fund_code: 'BAL',
    initial_investment: 5000,
    monthly_contribution: 100,
    source_of_funds: 'salary',
  }

  it('accepts a valid investment', () => {
    expect(investmentSchema.safeParse(base).success).toBe(true)
  })

  it('enforces the minimum initial investment', () => {
    expect(investmentSchema.safeParse({ ...base, initial_investment: 100 }).success).toBe(false)
  })
})

const validAddress = {
  line1: '1 George Street',
  line2: '',
  city: 'Sydney',
  state: 'NSW',
  postcode: '2000',
  country: 'AU',
  years_at_address: 5,
}

describe('addressSchema', () => {
  const postalOnly = [
    'PO Box 12',
    'p.o. box 12',
    'PO  BOX 12',
    'P.O.Box 12',
    'GPO Box 1234',
    'Post Office Box 7',
    'Locked Bag 5',
    'Private Bag 3',
    'Parcel Locker 1023456789',
    'PO Box12',
    'POBox123',
    'Locked Bag5',
    'P/O Box 1',
    'PO-Box 1',
  ]

  for (const field of ['line1', 'line2'] as const) {
    it.each(postalOnly)(`rejects postal-only ${field} "%s"`, (line) => {
      const result = addressSchema.safeParse({ ...validAddress, [field]: line })
      expect(result.success).toBe(false)
      if (!result.success) {
        expect(result.error.issues[0].message).toBe(RESIDENTIAL_ADDRESS_REQUIRED)
      }
    })
  }

  it.each([
    ['12 Boxhill Road', 'Sydney'],
    ['3 Station Street', 'Box Hill'],
    ['1 Post Office Lane', 'Hobart'],
    ['15 Expo Boulevard', 'Brisbane'],
  ])('accepts street address "%s, %s"', (line1, city) => {
    expect(addressSchema.safeParse({ ...validAddress, line1, city }).success).toBe(true)
  })
})
