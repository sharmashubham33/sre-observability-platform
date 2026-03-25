// Package main implements a custom Prometheus exporter in Go.
//
// It exposes business-level metrics that a real production system would track:
// - Active user sessions
// - Queue depth (work items waiting to be processed)
// - Cache hit rates
// - Database connection pool utilization
//
// These metrics complement the request-level metrics from the microservices,
// giving a full picture of system health beyond just HTTP status codes.
package main

import (
	"log"
	"math"
	"math/rand"
	"net/http"
	"os"
	"time"

	"github.com/prometheus/client_golang/prometheus"
	"github.com/prometheus/client_golang/prometheus/promhttp"
)

var (
	activeUsers = prometheus.NewGauge(prometheus.GaugeOpts{
		Name: "business_active_users",
		Help: "Number of currently active user sessions",
	})

	queueDepth = prometheus.NewGaugeVec(prometheus.GaugeOpts{
		Name: "business_queue_depth",
		Help: "Number of items waiting in processing queues",
	}, []string{"queue_name"})

	cacheHitRate = prometheus.NewGaugeVec(prometheus.GaugeOpts{
		Name: "business_cache_hit_rate",
		Help: "Cache hit rate (0.0 to 1.0)",
	}, []string{"cache_name"})

	dbPoolUtilization = prometheus.NewGauge(prometheus.GaugeOpts{
		Name: "business_db_pool_utilization",
		Help: "Database connection pool utilization (0.0 to 1.0)",
	})

	revenueProcessed = prometheus.NewCounter(prometheus.CounterOpts{
		Name: "business_revenue_processed_dollars_total",
		Help: "Total revenue processed in dollars",
	})

	orderFulfillmentDuration = prometheus.NewHistogram(prometheus.HistogramOpts{
		Name:    "business_order_fulfillment_seconds",
		Help:    "Time from order creation to fulfillment",
		Buckets: []float64{1, 5, 10, 30, 60, 120, 300, 600},
	})
)

func init() {
	prometheus.MustRegister(activeUsers)
	prometheus.MustRegister(queueDepth)
	prometheus.MustRegister(cacheHitRate)
	prometheus.MustRegister(dbPoolUtilization)
	prometheus.MustRegister(revenueProcessed)
	prometheus.MustRegister(orderFulfillmentDuration)
}

// simulateMetrics generates realistic-looking metric values that drift over time.
// Uses sine waves with noise to create patterns that look like real traffic.
func simulateMetrics() {
	ticker := time.NewTicker(5 * time.Second)
	defer ticker.Stop()

	startTime := time.Now()

	for range ticker.C {
		elapsed := time.Since(startTime).Seconds()

		// Active users: sine wave simulating daily traffic pattern (compressed to minutes for demo)
		baseUsers := 150.0 + 100.0*math.Sin(elapsed/60.0*math.Pi)
		activeUsers.Set(math.Max(10, baseUsers+rand.Float64()*30-15))

		// Queue depths: different queues with different patterns
		queueDepth.WithLabelValues("orders").Set(math.Max(0, 20+rand.Float64()*15-7))
		queueDepth.WithLabelValues("notifications").Set(math.Max(0, 5+rand.Float64()*10-5))
		queueDepth.WithLabelValues("analytics").Set(math.Max(0, 50+rand.Float64()*30-15))

		// Cache hit rates: generally high but with occasional dips
		cacheHitRate.WithLabelValues("redis").Set(0.92 + rand.Float64()*0.07)
		cacheHitRate.WithLabelValues("local").Set(0.85 + rand.Float64()*0.10)

		// DB pool: normally low, occasional spikes
		poolBase := 0.3 + 0.1*math.Sin(elapsed/30.0*math.Pi)
		if rand.Float64() < 0.05 {
			poolBase = 0.8 + rand.Float64()*0.15 // occasional spike
		}
		dbPoolUtilization.Set(math.Min(1.0, math.Max(0, poolBase+rand.Float64()*0.1)))

		// Revenue: steady stream
		revenueProcessed.Add(rand.Float64()*50 + 10)

		// Order fulfillment: mostly fast, some slow
		fulfillment := rand.ExpFloat64() * 15
		orderFulfillmentDuration.Observe(math.Min(600, fulfillment))
	}
}

func main() {
	port := os.Getenv("EXPORTER_PORT")
	if port == "" {
		port = "9100"
	}

	go simulateMetrics()

	http.Handle("/metrics", promhttp.Handler())
	http.HandleFunc("/health", func(w http.ResponseWriter, r *http.Request) {
		w.Header().Set("Content-Type", "application/json")
		w.Write([]byte(`{"status":"healthy","service":"go-exporter"}`))
	})

	log.Printf("Go business metrics exporter listening on :%s", port)
	log.Fatal(http.ListenAndServe(":"+port, nil))
}
