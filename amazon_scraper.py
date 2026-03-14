"""
Automação Playwright para capturar ofertas do dia da Amazon Brasil
Busca por "promoção do dia relâmpago" e captura produtos em CSV

IMPORTANTE: A Amazon possui proteções contra scraping. Se encontrar CAPTCHA,
você pode precisar resolver manualmente ou usar proxies/residencial IPs.
"""

import asyncio
import csv
from datetime import datetime
from playwright.async_api import async_playwright


async def main():
    # Lista para armazenar os produtos
    produtos = []

    async with async_playwright() as p:
        # Inicia o navegador
        # headless=False permite ver o que está acontecendo e resolver CAPTCHAs se necessário
        browser = await p.chromium.launch(headless=False)
        context = await browser.new_context(
            viewport={'width': 1920, 'height': 1080},
            user_agent='Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
        )
        page = await context.new_page()

        try:
            # Acessa a Amazon Brasil
            print("Acessando Amazon Brasil...")
            await page.goto('https://www.amazon.com.br/', timeout=60000)
            
            # Verifica se há CAPTCHA
            await asyncio.sleep(5)
            captcha_check = await page.query_selector('form[action*="/validateCaptcha"], input[id^="captch"]')
            if captcha_check:
                print("\n⚠️  CAPTCHA detectado! Por favor, resolva manualmente no navegador.")
                print("Aguardando resolução do CAPTCHA (até 60 segundos)...")
                for i in range(12):
                    await asyncio.sleep(5)
                    captcha_check = await page.query_selector('form[action*="/validateCaptcha"], input[id^="captch"]')
                    if not captcha_check:
                        print("CAPTCHA resolvido!")
                        break
                else:
                    print("Tempo esgotado para resolver CAPTCHA. Tente novamente.")
                    return

            # Aguarda a página carregar
            await page.wait_for_load_state('domcontentloaded', timeout=30000)
            await asyncio.sleep(2)

            # Digita na barra de busca
            print("\nDigitando na busca: 'promoção do dia relâmpago'...")
            search_box = await page.wait_for_selector('input#twotabsearchtextbox', timeout=15000)
            await search_box.click()
            await asyncio.sleep(0.5)
            await search_box.fill('promoção do dia relâmpago')
            await asyncio.sleep(1)

            # Pressiona Enter para buscar
            print("Enviando busca...")
            await page.keyboard.press('Enter')
            await page.wait_for_load_state('domcontentloaded', timeout=60000)
            await asyncio.sleep(3)

            # Verifica novamente se há CAPTCHA após busca
            captcha_check = await page.query_selector('form[action*="/validateCaptcha"], input[id^="captch"]')
            if captcha_check:
                print("\n⚠️  CAPTCHA detectado após busca! Por favor, resolva manualmente.")
                print("Aguardando resolução do CAPTCHA (até 60 segundos)...")
                for i in range(12):
                    await asyncio.sleep(5)
                    captcha_check = await page.query_selector('form[action*="/validateCaptcha"], input[id^="captch"]')
                    if not captcha_check:
                        print("CAPTCHA resolvido!")
                        break
                else:
                    print("Tempo esgotado para resolver CAPTCHA.")
                    return

            # Tenta clicar em "Ofertas do Dia" se aparecer
            print("\nProcurando por 'Ofertas do Dia'...")
            try:
                ofertas_link = await page.query_selector('a:has-text("Ofertas do Dia"), a:has-text("ofertas do dia")')
                if ofertas_link:
                    print("Clicando em 'Ofertas do Dia'...")
                    await ofertas_link.click()
                    await page.wait_for_load_state('domcontentloaded', timeout=30000)
                    await asyncio.sleep(3)
                else:
                    print("Link 'Ofertas do Dia' não encontrado, usando resultados da busca...")
            except Exception as e:
                print(f"Não foi possível clicar em Ofertas do Dia: {e}")

            # Aguarda os produtos carregarem
            print("Aguardando produtos carregarem...")
            await asyncio.sleep(3)

            # Captura os produtos
            product_selectors = [
                '[data-component-type="s-search-result"]',
                '.s-result-item[data-asin]',
            ]

            products_found = False
            for selector in product_selectors:
                try:
                    products = await page.query_selector_all(selector)
                    if products:
                        print(f"\n✓ Encontrados {len(products)} produtos usando selector: {selector}")
                        products_found = True
                        
                        for i, product in enumerate(products):
                            try:
                                asin = await product.get_attribute('data-asin')
                                if not asin:
                                    continue
                                
                                # Título do produto
                                title = ""
                                title_element = await product.query_selector('h2 a span, h2 span, .a-size-medium, .a-text-normal, span[dir="auto"]')
                                if title_element:
                                    title = await title_element.inner_text(timeout=5000)
                                
                                if not title or len(title) < 3:
                                    continue
                                
                                # Preço
                                price = "Preço não disponível"
                                price_element = await product.query_selector('.a-price-whole, .a-offscreen, [aria-label^="R$"], .a-price .a-offscreen')
                                if price_element:
                                    price = await price_element.inner_text(timeout=5000)
                                
                                # Link do produto
                                link = "Link não disponível"
                                link_element = await product.query_selector('h2 a, a.a-link-normal[href*="/dp/"]')
                                if link_element:
                                    link = await link_element.get_attribute('href', timeout=5000)
                                
                                # Avaliação (rating)
                                rating = "Sem avaliação"
                                rating_element = await product.query_selector('.a-icon-star-small .a-icon-alt, .a-icon-star .a-icon-alt')
                                if rating_element:
                                    rating = await rating_element.inner_text(timeout=5000)
                                
                                # Verifica se é oferta relâmpago
                                is_lightning = False
                                try:
                                    lightning_badge = await product.query_selector('text=Relâmpago, text=Oferta Relâmpago, .deal-badge')
                                    if lightning_badge:
                                        is_lightning = True
                                except:
                                    pass

                                produtos.append({
                                    'asin': asin,
                                    'titulo': title.strip()[:200],
                                    'preco': price.strip(),
                                    'link': f'https://www.amazon.com.br{link}' if link and link.startswith('/') else link,
                                    'avaliacao': rating.strip(),
                                    'oferta_relampago': 'Sim' if is_lightning else 'Não'
                                })
                                print(f"[{len(produtos)}] {title[:60]}... - {price}")
                            
                            except Exception as e:
                                print(f"Erro ao processar produto {i}: {e}")
                                continue
                        
                        break
                except Exception as e:
                    print(f"Erro com selector {selector}: {e}")
                    continue

            if not products_found:
                print("\n⚠️  Nenhum produto encontrado. Possíveis causas:")
                print("   - CAPTCHA bloqueando o acesso")
                print("   - Seletores desatualizados (Amazon mudou o layout)")
                print("   - Sem resultados para a busca")

            print(f"\n{'='*60}")
            print(f"Total de produtos capturados: {len(produtos)}")
            print(f"{'='*60}")

            # Salva em CSV
            if produtos:
                timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
                filename = f'amazon_ofertas_{timestamp}.csv'
                
                with open(filename, 'w', newline='', encoding='utf-8-sig') as csvfile:
                    fieldnames = ['asin', 'titulo', 'preco', 'link', 'avaliacao', 'oferta_relampago']
                    writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
                    
                    writer.writeheader()
                    writer.writerows(produtos)
                
                print(f"\n✓ Arquivo CSV salvo: {filename}")
                print(f"  Colunas: {', '.join(fieldnames)}")
            else:
                print("\n⚠️  Nenhum produto foi capturado.")

        except Exception as e:
            print(f"\n❌ Erro durante a execução: {e}")
            import traceback
            traceback.print_exc()

        finally:
            print("\nFechando navegador...")
            await browser.close()


if __name__ == '__main__':
    print("="*60)
    print("AUTOMAÇÃO AMAZON - CAPTURA DE OFERTAS")
    print("="*60)
    print("\nDicas:")
    print("- Se aparecer CAPTCHA, resolva manualmente no navegador que abrir")
    print("- O script aguardará até 60 segundos para resolução do CAPTCHA")
    print("- O arquivo CSV será salvo na pasta atual\n")
    
    asyncio.run(main())
