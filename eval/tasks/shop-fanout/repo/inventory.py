def in_stock(stock, item):
    return stock.get(item, 0) > 0
