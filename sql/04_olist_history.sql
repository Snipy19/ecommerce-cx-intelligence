CREATE VIEW monthly AS
WITH items AS (
 SELECT order_id, sum(price) AS merchandise, sum(freight_value) AS freight
 FROM order_items GROUP BY order_id
), paid AS (
 SELECT order_id, sum(payment_value) AS payments FROM order_payments GROUP BY order_id
), ratings AS (
 SELECT order_id, sum(review_score) AS scores, count(review_score) AS responses
 FROM order_reviews GROUP BY order_id
)
SELECT substr(order_purchase_timestamp, 1, 7) AS month, count(*) AS orders,
 count(*) FILTER (WHERE order_status = 'canceled') AS canceled,
 count(*) FILTER (WHERE order_status = 'delivered' AND order_delivered_customer_date IS NOT NULL
                  AND order_estimated_delivery_date IS NOT NULL) AS eligible,
 count(*) FILTER (WHERE order_status = 'delivered' AND
    CAST(order_delivered_customer_date AS DATE) > CAST(order_estimated_delivery_date AS DATE)) AS late,
 round(sum(coalesce(merchandise,0)),2) AS merchandise, round(sum(coalesce(freight,0)),2) AS freight,
 round(sum(coalesce(payments,0)),2) AS payments, sum(coalesce(scores,0)) AS scores,
 sum(coalesce(responses,0)) AS responses
FROM orders LEFT JOIN items USING(order_id) LEFT JOIN paid USING(order_id)
LEFT JOIN ratings USING(order_id) GROUP BY 1;
