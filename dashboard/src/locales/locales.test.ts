import { expect, test } from 'vitest'
import en from './en.json'
import ptBR from './pt-BR.json'

test('every language of the dashboard has the same texts', () => {
  expect(Object.keys(ptBR).sort()).toEqual(Object.keys(en).sort())
})
