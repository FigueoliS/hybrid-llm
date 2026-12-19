#!/usr/bin/env python3
"""Generates the 5 hard tasks (tasks 8-12). Run: python3 build_tasks2.py"""
import json, os

HERE = os.path.dirname(os.path.abspath(__file__))
SUFFIX = ("Answer ONLY with Java source files. Start each file with a first line comment "
          "`// File: src/main/java/com/example/demo/...` followed by the full file contents, "
          "each in its own ```java fenced block. No explanations. Do not write tests.")
J = "src/main/java/com/example/demo/"
T = "src/test/java/com/example/demo/"
TASKS = []

def task(id, title, difficulty, spec, test_class, given, hidden, ref, given_in_prompt_intro=None):
    prompt = spec.strip() + "\n"
    if given:
        prompt += "\n" + (given_in_prompt_intro or "The following files already exist in the project (verbatim):") + "\n"
        for p, c in given.items():
            prompt += f"\n// File: {p}\n```java\n{c.strip()}\n```\n"
    prompt += "\n" + SUFFIX
    TASKS.append(dict(id=id, title=title, difficulty=difficulty, prompt=prompt, given_files=given,
                      hidden_tests=hidden, test_class=test_class, reference_files=ref))

COMMON = ("Project context: Spring Boot 3.5, Java 21, Maven, base package `com.example.demo` "
          "(main class `com.example.demo.DemoApplication` already exists). Dependencies available: "
          "spring-boot-starter-web, spring-boot-starter-data-jpa, spring-boot-starter-validation, H2 "
          "(in-memory, ddl-auto=create-drop, open-in-view=false). Use jakarta.* imports.\n\n")

# ================================================================ rate_limiter
task("rate_limiter", "Token-bucket rate limiter with injectable clock and 429 interceptor", 4, COMMON + r'''
Implement a thread-safe per-key token-bucket rate limiter plus a Spring MVC interceptor, in package `com.example.demo.ratelimit`.

1. `public class TokenBucketRateLimiter` with constructor `TokenBucketRateLimiter(int capacity, double refillPerSecond, java.time.Clock clock)`:
   - Throws `IllegalArgumentException` if `capacity <= 0`, `refillPerSecond <= 0` or `clock == null`.
   - Every key has its own bucket, created lazily and full (`capacity` tokens) the first time it is seen. Tokens are fractional (double).
   - Refill is computed lazily from `clock.millis()`: `tokens = min(capacity, tokens + elapsedMillis / 1000.0 * refillPerSecond)`. If the clock moves backwards, treat elapsed time as 0.
   - `public boolean tryAcquire(String key)`: refills, then if `tokens >= 1` consumes one token and returns true, otherwise returns false (and consumes nothing). A null key throws `IllegalArgumentException`.
   - `public long retryAfterMillis(String key)`: after refilling, returns 0 if at least one token is available, otherwise the number of milliseconds until one full token is available, computed as `(long) Math.ceil((1 - tokens) / refillPerSecond * 1000)`. It never consumes tokens.
   - Must be correct under heavy concurrency: with capacity 100 and a tiny refill rate on a frozen clock, exactly 100 of many parallel `tryAcquire` calls on one key must succeed.
2. `public class RateLimitInterceptor implements org.springframework.web.servlet.HandlerInterceptor` with constructor `RateLimitInterceptor(TokenBucketRateLimiter limiter)`. In `preHandle`:
   - The key is the value of request header `X-Api-Key` if present and non-blank, otherwise `request.getRemoteAddr()`.
   - If `tryAcquire(key)` succeeds, return true.
   - Otherwise set response status 429, set header `Retry-After` to the number of whole seconds to wait (`retryAfterMillis` rounded UP to seconds, at least 1) and return false.
Do not register the interceptor in any configuration (tests wire it manually). Do not add controllers.
''', "com.example.demo.ratelimit.RateLimiterTest", {}, {
T + "ratelimit/RateLimiterTest.java": r'''package com.example.demo.ratelimit;

import static org.junit.jupiter.api.Assertions.*;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneId;
import java.util.concurrent.*;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.setup.MockMvcBuilders;

class RateLimiterTest {
    static class MutableClock extends Clock {
        private volatile Instant now = Instant.parse("2024-01-01T00:00:00Z");
        void advance(Duration d) { now = now.plus(d); }
        @Override public ZoneId getZone() { return ZoneId.of("UTC"); }
        @Override public Clock withZone(ZoneId zone) { return this; }
        @Override public Instant instant() { return now; }
    }

    @RestController
    static class Ctl { @GetMapping("/ping") String ping() { return "pong"; } }

    @Test void burstThenDeny() {
        MutableClock c = new MutableClock();
        TokenBucketRateLimiter l = new TokenBucketRateLimiter(3, 1.0, c);
        assertTrue(l.tryAcquire("a"));
        assertTrue(l.tryAcquire("a"));
        assertTrue(l.tryAcquire("a"));
        assertFalse(l.tryAcquire("a"));
        assertFalse(l.tryAcquire("a"));
    }

    @Test void partialRefillAndRetryAfter() {
        MutableClock c = new MutableClock();
        TokenBucketRateLimiter l = new TokenBucketRateLimiter(2, 1.0, c);
        assertEquals(0, l.retryAfterMillis("k"));
        assertTrue(l.tryAcquire("k"));
        assertTrue(l.tryAcquire("k"));
        assertEquals(1000, l.retryAfterMillis("k"));
        c.advance(Duration.ofMillis(500));
        assertFalse(l.tryAcquire("k"));
        assertEquals(500, l.retryAfterMillis("k"));
        c.advance(Duration.ofMillis(500));
        assertEquals(0, l.retryAfterMillis("k"));
        assertTrue(l.tryAcquire("k"));
        assertFalse(l.tryAcquire("k"));
    }

    @Test void refillIsCappedAtCapacity() {
        MutableClock c = new MutableClock();
        TokenBucketRateLimiter l = new TokenBucketRateLimiter(2, 10.0, c);
        assertTrue(l.tryAcquire("k"));
        c.advance(Duration.ofHours(1));
        assertTrue(l.tryAcquire("k"));
        assertTrue(l.tryAcquire("k"));
        assertFalse(l.tryAcquire("k"));
    }

    @Test void keysAreIndependent() {
        MutableClock c = new MutableClock();
        TokenBucketRateLimiter l = new TokenBucketRateLimiter(1, 1.0, c);
        assertTrue(l.tryAcquire("a"));
        assertFalse(l.tryAcquire("a"));
        assertTrue(l.tryAcquire("b"));
        assertFalse(l.tryAcquire("b"));
    }

    @Test void clockGoingBackwardsDoesNotRefill() {
        MutableClock c = new MutableClock();
        TokenBucketRateLimiter l = new TokenBucketRateLimiter(1, 1.0, c);
        assertTrue(l.tryAcquire("a"));
        c.advance(Duration.ofSeconds(-30));
        assertFalse(l.tryAcquire("a"));
    }

    @Test void invalidArguments() {
        MutableClock c = new MutableClock();
        assertThrows(IllegalArgumentException.class, () -> new TokenBucketRateLimiter(0, 1.0, c));
        assertThrows(IllegalArgumentException.class, () -> new TokenBucketRateLimiter(-1, 1.0, c));
        assertThrows(IllegalArgumentException.class, () -> new TokenBucketRateLimiter(1, 0.0, c));
        assertThrows(IllegalArgumentException.class, () -> new TokenBucketRateLimiter(1, 1.0, null));
        TokenBucketRateLimiter l = new TokenBucketRateLimiter(1, 1.0, c);
        assertThrows(IllegalArgumentException.class, () -> l.tryAcquire(null));
    }

    @Test void concurrentAcquireIsExact() throws Exception {
        MutableClock c = new MutableClock();
        TokenBucketRateLimiter l = new TokenBucketRateLimiter(100, 0.001, c);
        ExecutorService ex = Executors.newFixedThreadPool(16);
        AtomicInteger ok = new AtomicInteger();
        CountDownLatch start = new CountDownLatch(1);
        java.util.List<Future<?>> fs = new java.util.ArrayList<>();
        for (int t = 0; t < 16; t++) {
            fs.add(ex.submit(() -> {
                start.await();
                for (int i = 0; i < 100; i++) if (l.tryAcquire("shared")) ok.incrementAndGet();
                return null;
            }));
        }
        start.countDown();
        for (Future<?> f : fs) f.get(20, TimeUnit.SECONDS);
        ex.shutdownNow();
        assertEquals(100, ok.get());
    }

    @Test void interceptorReturns429WithRetryAfter() throws Exception {
        MutableClock c = new MutableClock();
        TokenBucketRateLimiter l = new TokenBucketRateLimiter(2, 0.5, c);
        MockMvc mvc = MockMvcBuilders.standaloneSetup(new Ctl()).addInterceptors(new RateLimitInterceptor(l)).build();
        mvc.perform(get("/ping")).andExpect(status().isOk()).andExpect(content().string("pong"));
        mvc.perform(get("/ping")).andExpect(status().isOk());
        mvc.perform(get("/ping")).andExpect(status().isTooManyRequests()).andExpect(header().string("Retry-After", "2"));
        c.advance(Duration.ofMillis(1500));
        mvc.perform(get("/ping")).andExpect(status().isTooManyRequests()).andExpect(header().string("Retry-After", "1"));
        c.advance(Duration.ofMillis(500));
        mvc.perform(get("/ping")).andExpect(status().isOk());
    }

    @Test void interceptorKeysByApiKeyHeader() throws Exception {
        MutableClock c = new MutableClock();
        TokenBucketRateLimiter l = new TokenBucketRateLimiter(1, 0.5, c);
        MockMvc mvc = MockMvcBuilders.standaloneSetup(new Ctl()).addInterceptors(new RateLimitInterceptor(l)).build();
        mvc.perform(get("/ping").header("X-Api-Key", "alice")).andExpect(status().isOk());
        mvc.perform(get("/ping").header("X-Api-Key", "alice")).andExpect(status().isTooManyRequests());
        mvc.perform(get("/ping").header("X-Api-Key", "bob")).andExpect(status().isOk());
        // no header: falls back to remote address, which is separate from the api keys
        mvc.perform(get("/ping")).andExpect(status().isOk());
        mvc.perform(get("/ping")).andExpect(status().isTooManyRequests());
        // blank header falls back to remote address too (already exhausted)
        mvc.perform(get("/ping").header("X-Api-Key", "  ")).andExpect(status().isTooManyRequests());
    }
}
'''}, {
J + "ratelimit/TokenBucketRateLimiter.java": r'''package com.example.demo.ratelimit;

import java.time.Clock;
import java.util.concurrent.ConcurrentHashMap;

public class TokenBucketRateLimiter {
    private static final class Bucket {
        double tokens;
        long last;
        Bucket(double tokens, long last) { this.tokens = tokens; this.last = last; }
    }

    private final int capacity;
    private final double refillPerSecond;
    private final Clock clock;
    private final ConcurrentHashMap<String, Bucket> buckets = new ConcurrentHashMap<>();

    public TokenBucketRateLimiter(int capacity, double refillPerSecond, Clock clock) {
        if (capacity <= 0 || refillPerSecond <= 0 || clock == null) throw new IllegalArgumentException("invalid arguments");
        this.capacity = capacity;
        this.refillPerSecond = refillPerSecond;
        this.clock = clock;
    }

    private Bucket refilled(String key) {
        if (key == null) throw new IllegalArgumentException("key");
        long now = clock.millis();
        Bucket b = buckets.computeIfAbsent(key, k -> new Bucket(capacity, now));
        // caller must hold the bucket lock
        long elapsed = Math.max(0, now - b.last);
        b.tokens = Math.min(capacity, b.tokens + elapsed / 1000.0 * refillPerSecond);
        if (now > b.last) b.last = now;
        return b;
    }

    public boolean tryAcquire(String key) {
        if (key == null) throw new IllegalArgumentException("key");
        Bucket b = buckets.computeIfAbsent(key, k -> new Bucket(capacity, clock.millis()));
        synchronized (b) {
            refilled(key);
            if (b.tokens >= 1) { b.tokens -= 1; return true; }
            return false;
        }
    }

    public long retryAfterMillis(String key) {
        if (key == null) throw new IllegalArgumentException("key");
        Bucket b = buckets.computeIfAbsent(key, k -> new Bucket(capacity, clock.millis()));
        synchronized (b) {
            refilled(key);
            if (b.tokens >= 1) return 0;
            return (long) Math.ceil((1 - b.tokens) / refillPerSecond * 1000);
        }
    }
}
''',
J + "ratelimit/RateLimitInterceptor.java": r'''package com.example.demo.ratelimit;

import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import org.springframework.web.servlet.HandlerInterceptor;

public class RateLimitInterceptor implements HandlerInterceptor {
    private final TokenBucketRateLimiter limiter;

    public RateLimitInterceptor(TokenBucketRateLimiter limiter) { this.limiter = limiter; }

    @Override
    public boolean preHandle(HttpServletRequest request, HttpServletResponse response, Object handler) {
        String key = request.getHeader("X-Api-Key");
        if (key == null || key.isBlank()) key = request.getRemoteAddr();
        if (limiter.tryAcquire(key)) return true;
        long seconds = Math.max(1, (long) Math.ceil(limiter.retryAfterMillis(key) / 1000.0));
        response.setStatus(429);
        response.setHeader("Retry-After", String.valueOf(seconds));
        return false;
    }
}
'''})

# ================================================================ pagination_search
PRODUCT = '''package com.example.demo.product;

import jakarta.persistence.*;
import java.math.BigDecimal;

@Entity
@Table(name = "products")
public class Product {
    @Id @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;
    @Column(nullable = false)
    private String name;
    @Column(nullable = false)
    private String category;
    @Column(nullable = false, precision = 10, scale = 2)
    private BigDecimal price;
    @Column(nullable = false)
    private boolean inStock;

    protected Product() {}

    public Product(String name, String category, BigDecimal price, boolean inStock) {
        this.name = name; this.category = category; this.price = price; this.inStock = inStock;
    }

    public Long getId() { return id; }
    public String getName() { return name; }
    public String getCategory() { return category; }
    public BigDecimal getPrice() { return price; }
    public boolean isInStock() { return inStock; }
}
'''
PREPO = '''package com.example.demo.product;

import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.JpaSpecificationExecutor;

public interface ProductRepository extends JpaRepository<Product, Long>, JpaSpecificationExecutor<Product> {
}
'''
task("pagination_search", "Product search with JPA Specifications, sorting and page DTO", 4, COMMON + r'''
Implement a product search endpoint in package `com.example.demo.product` using Spring Data JPA `Specification` + `Pageable`. The entity `Product` and `ProductRepository` (which already extends `JpaSpecificationExecutor<Product>`) are given; do not rewrite them.

`GET /api/products/search` with optional query parameters (all combinable, combined with AND):
- `name`: case-insensitive "contains" match on the product name. Blank/absent means no filter.
- `category`: case-insensitive exact match on the category. Blank/absent means no filter.
- `minPrice`, `maxPrice` (decimal): inclusive price bounds, each optional. If both are given and `minPrice > maxPrice` respond 400.
- `inStock` (boolean): when present, only products whose `inStock` equals it.
- `page` (default 0, must be >= 0), `size` (default 10, must be >= 1; values above 50 are silently clamped to 50). Invalid values respond 400.
- `sort` (default `id,asc`): format `field,direction` or just `field` (direction defaults to asc; direction is case-insensitive `asc`/`desc`). Allowed fields: `id`, `name`, `category`, `price`. Any other field or direction responds 400. Results must always have a deterministic order: when sorting by a field other than `id`, add `id` ascending as a tie-breaker.
Responses use a DTO, never the entity. Build the page object explicitly; JSON of a 200 response:
`{"content":[{"id":1,"name":"..","category":"..","price":12.50,"inStock":true}],"page":0,"size":10,"totalElements":12,"totalPages":2,"first":true,"last":false}`
where `page`/`size` echo the effective (clamped) values. A page beyond the last one returns an empty `content` with the correct `totalElements`/`totalPages`. Any 400 can be produced by any mechanism (e.g. `ResponseStatusException`). Put the specification logic in a reusable class (e.g. `ProductSpecifications`), keep the controller thin.
''', "com.example.demo.product.ProductSearchTest",
{J + "product/Product.java": PRODUCT, J + "product/ProductRepository.java": PREPO}, {
T + "product/ProductSearchTest.java": r'''package com.example.demo.product;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

import java.math.BigDecimal;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.ResultActions;

@SpringBootTest
@AutoConfigureMockMvc
class ProductSearchTest {
    @Autowired MockMvc mvc;
    @Autowired ProductRepository repo;

    private static Product p(String n, String c, String price, boolean s) { return new Product(n, c, new BigDecimal(price), s); }

    @BeforeEach void seed() {
        repo.deleteAll();
        repo.saveAll(java.util.List.of(
            p("Laptop Pro", "Electronics", "1500.00", true), p("Laptop Air", "Electronics", "999.99", true),
            p("Phone X", "Electronics", "799.00", false), p("Phone Mini", "Electronics", "399.00", true),
            p("Desk Lamp", "Home", "25.50", true), p("Desk Chair", "Home", "120.00", false),
            p("Coffee Mug", "Home", "8.00", true), p("Novel Book", "Books", "15.00", true),
            p("Cook Book", "Books", "30.00", false), p("Atlas", "Books", "45.00", true),
            p("Headphones", "Electronics", "199.00", true), p("Notebook", "Books", "5.00", true)));
    }

    private ResultActions search(String qs) throws Exception { return mvc.perform(get("/api/products/search" + qs)); }

    @Test void defaultsAndPagingShape() throws Exception {
        search("").andExpect(status().isOk())
            .andExpect(jsonPath("$.content.length()").value(10)).andExpect(jsonPath("$.page").value(0))
            .andExpect(jsonPath("$.size").value(10)).andExpect(jsonPath("$.totalElements").value(12))
            .andExpect(jsonPath("$.totalPages").value(2)).andExpect(jsonPath("$.first").value(true))
            .andExpect(jsonPath("$.last").value(false)).andExpect(jsonPath("$.content[0].name").value("Laptop Pro"))
            .andExpect(jsonPath("$.content[0].category").value("Electronics")).andExpect(jsonPath("$.content[0].inStock").value(true))
            .andExpect(jsonPath("$.content[0].id").isNumber()).andExpect(jsonPath("$.content[0].price").value(1500.0));
    }

    @Test void lastPageAndBeyond() throws Exception {
        search("?page=2&size=5").andExpect(status().isOk()).andExpect(jsonPath("$.content.length()").value(2))
            .andExpect(jsonPath("$.content[0].name").value("Headphones")).andExpect(jsonPath("$.content[1].name").value("Notebook"))
            .andExpect(jsonPath("$.totalPages").value(3)).andExpect(jsonPath("$.first").value(false)).andExpect(jsonPath("$.last").value(true));
        search("?page=9&size=5").andExpect(status().isOk()).andExpect(jsonPath("$.content.length()").value(0))
            .andExpect(jsonPath("$.totalElements").value(12)).andExpect(jsonPath("$.totalPages").value(3));
    }

    @Test void nameFilterIsCaseInsensitiveContains() throws Exception {
        search("?name=LAPTOP").andExpect(jsonPath("$.totalElements").value(2));
        search("?name=book").andExpect(jsonPath("$.totalElements").value(3));
        search("?name=").andExpect(jsonPath("$.totalElements").value(12));
        search("?name=zzz").andExpect(status().isOk()).andExpect(jsonPath("$.totalElements").value(0)).andExpect(jsonPath("$.totalPages").value(0));
    }

    @Test void categoryAndInStockFilters() throws Exception {
        search("?category=books").andExpect(jsonPath("$.totalElements").value(4));
        search("?category=books&inStock=true").andExpect(jsonPath("$.totalElements").value(3));
        search("?inStock=false").andExpect(jsonPath("$.totalElements").value(3));
    }

    @Test void priceRangeIsInclusive() throws Exception {
        search("?minPrice=20&maxPrice=120").andExpect(jsonPath("$.totalElements").value(4));
        search("?minPrice=1500").andExpect(jsonPath("$.totalElements").value(1));
        search("?maxPrice=5").andExpect(jsonPath("$.totalElements").value(1));
    }

    @Test void combinedFilters() throws Exception {
        search("?name=book&category=Books&minPrice=10").andExpect(jsonPath("$.totalElements").value(2));
        search("?category=electronics&inStock=true&maxPrice=1000&sort=price,asc").andExpect(jsonPath("$.totalElements").value(3))
            .andExpect(jsonPath("$.content[0].name").value("Headphones")).andExpect(jsonPath("$.content[1].name").value("Phone Mini")).andExpect(jsonPath("$.content[2].name").value("Laptop Air"));
    }

    @Test void sortingWithTieBreaker() throws Exception {
        search("?sort=price,desc&size=3").andExpect(jsonPath("$.content[0].name").value("Laptop Pro"))
            .andExpect(jsonPath("$.content[1].name").value("Laptop Air")).andExpect(jsonPath("$.content[2].name").value("Phone X"));
        search("?sort=category,asc&size=4").andExpect(jsonPath("$.content[0].name").value("Novel Book"))
            .andExpect(jsonPath("$.content[1].name").value("Cook Book")).andExpect(jsonPath("$.content[2].name").value("Atlas"))
            .andExpect(jsonPath("$.content[3].name").value("Notebook"));
        search("?sort=name&size=2").andExpect(jsonPath("$.content[0].name").value("Atlas")).andExpect(jsonPath("$.content[1].name").value("Coffee Mug"));
        search("?sort=NAME,DESC&size=1").andExpect(status().isBadRequest());
        search("?sort=name,DESC&size=1").andExpect(jsonPath("$.content[0].name").value("Phone X"));
    }

    @Test void sizeIsClamped() throws Exception {
        search("?size=1000").andExpect(status().isOk()).andExpect(jsonPath("$.size").value(50)).andExpect(jsonPath("$.content.length()").value(12));
    }

    @Test void invalidParametersAre400() throws Exception {
        search("?page=-1").andExpect(status().isBadRequest());
        search("?size=0").andExpect(status().isBadRequest());
        search("?sort=secret,asc").andExpect(status().isBadRequest());
        search("?sort=price,sideways").andExpect(status().isBadRequest());
        search("?minPrice=50&maxPrice=10").andExpect(status().isBadRequest());
        search("?minPrice=abc").andExpect(status().isBadRequest());
    }
}
'''}, {
J + "product/ProductSpecifications.java": r'''package com.example.demo.product;

import java.math.BigDecimal;
import java.util.ArrayList;
import java.util.List;
import org.springframework.data.jpa.domain.Specification;

public final class ProductSpecifications {
    private ProductSpecifications() {}

    public static Specification<Product> filter(String name, String category, BigDecimal min, BigDecimal max, Boolean inStock) {
        return (root, query, cb) -> {
            List<jakarta.persistence.criteria.Predicate> ps = new ArrayList<>();
            if (name != null && !name.isBlank()) ps.add(cb.like(cb.lower(root.get("name")), "%" + name.trim().toLowerCase() + "%"));
            if (category != null && !category.isBlank()) ps.add(cb.equal(cb.lower(root.get("category")), category.trim().toLowerCase()));
            if (min != null) ps.add(cb.greaterThanOrEqualTo(root.<BigDecimal>get("price"), min));
            if (max != null) ps.add(cb.lessThanOrEqualTo(root.<BigDecimal>get("price"), max));
            if (inStock != null) ps.add(cb.equal(root.get("inStock"), inStock));
            return cb.and(ps.toArray(new jakarta.persistence.criteria.Predicate[0]));
        };
    }
}
''',
J + "product/ProductDto.java": r'''package com.example.demo.product;

import java.math.BigDecimal;

public record ProductDto(Long id, String name, String category, BigDecimal price, boolean inStock) {
    static ProductDto from(Product p) { return new ProductDto(p.getId(), p.getName(), p.getCategory(), p.getPrice(), p.isInStock()); }
}
''',
J + "product/PageDto.java": r'''package com.example.demo.product;

import java.util.List;

public record PageDto<T>(List<T> content, int page, int size, long totalElements, int totalPages, boolean first, boolean last) {}
''',
J + "product/ProductSearchController.java": r'''package com.example.demo.product;

import java.math.BigDecimal;
import java.util.Set;
import org.springframework.data.domain.*;
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.server.ResponseStatusException;

@RestController
@RequestMapping("/api/products")
public class ProductSearchController {
    private static final Set<String> FIELDS = Set.of("id", "name", "category", "price");
    private final ProductRepository repo;

    public ProductSearchController(ProductRepository repo) { this.repo = repo; }

    private static ResponseStatusException bad(String m) { return new ResponseStatusException(HttpStatus.BAD_REQUEST, m); }

    @GetMapping("/search")
    public PageDto<ProductDto> search(@RequestParam(required = false) String name, @RequestParam(required = false) String category,
            @RequestParam(required = false) BigDecimal minPrice, @RequestParam(required = false) BigDecimal maxPrice,
            @RequestParam(required = false) Boolean inStock, @RequestParam(defaultValue = "0") int page,
            @RequestParam(defaultValue = "10") int size, @RequestParam(defaultValue = "id,asc") String sort) {
        if (page < 0) throw bad("page");
        if (size < 1) throw bad("size");
        size = Math.min(size, 50);
        if (minPrice != null && maxPrice != null && minPrice.compareTo(maxPrice) > 0) throw bad("price range");
        String[] parts = sort.split(",");
        String field = parts[0].trim();
        String dir = parts.length > 1 ? parts[1].trim().toLowerCase() : "asc";
        if (parts.length > 2 || !FIELDS.contains(field) || !(dir.equals("asc") || dir.equals("desc"))) throw bad("sort");
        Sort s = Sort.by(dir.equals("desc") ? Sort.Direction.DESC : Sort.Direction.ASC, field);
        if (!field.equals("id")) s = s.and(Sort.by(Sort.Direction.ASC, "id"));
        Page<Product> r = repo.findAll(ProductSpecifications.filter(name, category, minPrice, maxPrice, inStock), PageRequest.of(page, size, s));
        return new PageDto<>(r.getContent().stream().map(ProductDto::from).toList(), page, size,
                r.getTotalElements(), r.getTotalPages(), r.isFirst(), r.isLast());
    }
}
'''})

# ================================================================ event_sourcing_account
task("event_sourcing_account", "Event-sourced bank account with idempotent events", 4, COMMON + r'''
Implement a small event-sourced bank account module in package `com.example.demo.account`. No persistence and no web layer: everything is in memory and thread-safe (plain Java classes plus one Spring `@Service`).

Types (exact names/signatures, tests use them directly):
- `public enum EventType { OPENED, DEPOSITED, WITHDRAWN }`
- `public record AccountEvent(String eventId, String accountId, EventType type, long amount)` (amount is in cents; it is 0 for OPENED)
- `public class InsufficientFundsException extends RuntimeException` and `public class AccountNotFoundException extends RuntimeException` (each with a `(String message)` constructor).
- `@Service public class AccountService` with a public no-arg constructor and these methods:
  - `boolean open(String accountId, String eventId)`
  - `boolean deposit(String accountId, String eventId, long amount)`
  - `boolean withdraw(String accountId, String eventId, long amount)`
  - `long balance(String accountId)`: current balance obtained by replaying the account's events.
  - `List<AccountEvent> events(String accountId)`: an unmodifiable snapshot copy of the account's events in order.
  - `long balanceAt(String accountId, int version)`: balance after replaying only the first `version` events (0 <= version <= number of events, otherwise `IllegalArgumentException`; version 0 gives 0).
  - `public static long replay(List<AccountEvent> events)`: pure fold of events into a balance. Empty list gives 0. The first event must be OPENED, no later event may be OPENED, and the running balance must never become negative; otherwise throw `IllegalStateException`.
Rules for the three command methods (return true when a new event was appended, false when ignored as a duplicate):
1. Idempotency comes first: if `eventId` was already recorded by ANY successfully applied command (on any account), return false and change nothing, regardless of the other arguments.
2. Then validate: null/blank ids -> `IllegalArgumentException`; `deposit`/`withdraw` with `amount <= 0` -> `IllegalArgumentException`.
3. `open` on an already opened account -> `IllegalStateException`. `deposit`/`withdraw` (and `balance`, `events`, `balanceAt`) on an account that was never opened -> `AccountNotFoundException`.
4. `withdraw` of more than the current balance -> `InsufficientFundsException`; in that case NO event is stored and the `eventId` is NOT consumed (the same eventId may be used later for a valid command). Withdrawing exactly the balance is allowed.
5. Commands must be atomic under concurrency: the same eventId submitted from many threads must apply exactly once, and concurrent withdrawals must never overdraw the account.
''', "com.example.demo.account.AccountServiceTest", {}, {
T + "account/AccountServiceTest.java": r'''package com.example.demo.account;

import static org.junit.jupiter.api.Assertions.*;

import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.*;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;

class AccountServiceTest {
    private AccountService svc() { return new AccountService(); }

    @Test void openDepositWithdrawAndBalance() {
        AccountService s = svc();
        assertTrue(s.open("A", "e1"));
        assertEquals(0, s.balance("A"));
        assertTrue(s.deposit("A", "e2", 500));
        assertTrue(s.withdraw("A", "e3", 200));
        assertEquals(300, s.balance("A"));
        List<AccountEvent> ev = s.events("A");
        assertEquals(3, ev.size());
        assertEquals(new AccountEvent("e1", "A", EventType.OPENED, 0), ev.get(0));
        assertEquals(new AccountEvent("e2", "A", EventType.DEPOSITED, 500), ev.get(1));
        assertEquals(new AccountEvent("e3", "A", EventType.WITHDRAWN, 200), ev.get(2));
    }

    @Test void duplicateEventIdIsIgnoredEvenAcrossAccounts() {
        AccountService s = svc();
        assertTrue(s.open("A", "e1"));
        assertTrue(s.open("B", "e2"));
        assertTrue(s.deposit("A", "d1", 100));
        assertFalse(s.deposit("A", "d1", 100));
        assertFalse(s.deposit("B", "d1", 999));
        assertFalse(s.withdraw("A", "d1", 1));
        assertEquals(100, s.balance("A"));
        assertEquals(0, s.balance("B"));
        assertEquals(2, s.events("A").size());
    }

    @Test void overdraftRejectedAndEventIdNotConsumed() {
        AccountService s = svc();
        s.open("A", "e1");
        s.deposit("A", "e2", 100);
        assertThrows(InsufficientFundsException.class, () -> s.withdraw("A", "w1", 101));
        assertEquals(100, s.balance("A"));
        assertEquals(2, s.events("A").size());
        assertTrue(s.withdraw("A", "w1", 100));   // exactly the balance; same eventId is still usable
        assertEquals(0, s.balance("A"));
        assertThrows(InsufficientFundsException.class, () -> s.withdraw("A", "w2", 1));
    }

    @Test void validationAndStateErrors() {
        AccountService s = svc();
        assertThrows(AccountNotFoundException.class, () -> s.deposit("X", "e1", 10));
        assertThrows(AccountNotFoundException.class, () -> s.withdraw("X", "e2", 10));
        assertThrows(AccountNotFoundException.class, () -> s.balance("X"));
        assertThrows(AccountNotFoundException.class, () -> s.events("X"));
        s.open("A", "e3");
        assertThrows(IllegalStateException.class, () -> s.open("A", "e4"));
        assertThrows(IllegalArgumentException.class, () -> s.deposit("A", "e5", 0));
        assertThrows(IllegalArgumentException.class, () -> s.deposit("A", "e5", -5));
        assertThrows(IllegalArgumentException.class, () -> s.withdraw("A", "e6", 0));
        assertThrows(IllegalArgumentException.class, () -> s.deposit("A", " ", 5));
        assertThrows(IllegalArgumentException.class, () -> s.deposit(null, "e7", 5));
        assertThrows(IllegalArgumentException.class, () -> s.open("A2", null));
        assertTrue(s.deposit("A", "e5", 5));   // rejected commands did not consume e5
        assertEquals(1, s.events("A").size() - 1);
    }

    @Test void balanceAtVersions() {
        AccountService s = svc();
        s.open("A", "e1");
        s.deposit("A", "e2", 100);
        s.deposit("A", "e3", 50);
        s.withdraw("A", "e4", 30);
        assertEquals(0, s.balanceAt("A", 0));
        assertEquals(0, s.balanceAt("A", 1));
        assertEquals(100, s.balanceAt("A", 2));
        assertEquals(150, s.balanceAt("A", 3));
        assertEquals(120, s.balanceAt("A", 4));
        assertThrows(IllegalArgumentException.class, () -> s.balanceAt("A", 5));
        assertThrows(IllegalArgumentException.class, () -> s.balanceAt("A", -1));
    }

    @Test void eventsSnapshotIsUnmodifiableAndDetached() {
        AccountService s = svc();
        s.open("A", "e1");
        List<AccountEvent> snap = s.events("A");
        assertThrows(UnsupportedOperationException.class, () -> snap.add(new AccountEvent("x", "A", EventType.DEPOSITED, 1)));
        s.deposit("A", "e2", 10);
        assertEquals(1, snap.size());
        assertEquals(2, s.events("A").size());
    }

    @Test void replayPureFunction() {
        assertEquals(0, AccountService.replay(List.of()));
        assertEquals(70, AccountService.replay(List.of(
            new AccountEvent("1", "A", EventType.OPENED, 0), new AccountEvent("2", "A", EventType.DEPOSITED, 100),
            new AccountEvent("3", "A", EventType.WITHDRAWN, 30))));
        assertThrows(IllegalStateException.class, () -> AccountService.replay(List.of(new AccountEvent("1", "A", EventType.DEPOSITED, 5))));
        assertThrows(IllegalStateException.class, () -> AccountService.replay(List.of(
            new AccountEvent("1", "A", EventType.OPENED, 0), new AccountEvent("2", "A", EventType.OPENED, 0))));
        assertThrows(IllegalStateException.class, () -> AccountService.replay(List.of(
            new AccountEvent("1", "A", EventType.OPENED, 0), new AccountEvent("2", "A", EventType.WITHDRAWN, 1))));
    }

    @Test void sameEventIdConcurrentlyAppliesOnce() throws Exception {
        AccountService s = svc();
        s.open("A", "e0");
        ExecutorService ex = Executors.newFixedThreadPool(16);
        CountDownLatch go = new CountDownLatch(1);
        AtomicInteger applied = new AtomicInteger();
        List<Future<?>> fs = new ArrayList<>();
        for (int i = 0; i < 32; i++) fs.add(ex.submit(() -> { go.await(); if (s.deposit("A", "same", 10)) applied.incrementAndGet(); return null; }));
        go.countDown();
        for (Future<?> f : fs) f.get(20, TimeUnit.SECONDS);
        ex.shutdownNow();
        assertEquals(1, applied.get());
        assertEquals(10, s.balance("A"));
    }

    @Test void concurrentWithdrawalsNeverOverdraw() throws Exception {
        AccountService s = svc();
        s.open("A", "e0");
        s.deposit("A", "e1", 100);
        ExecutorService ex = Executors.newFixedThreadPool(16);
        CountDownLatch go = new CountDownLatch(1);
        AtomicInteger ok = new AtomicInteger();
        AtomicInteger rejected = new AtomicInteger();
        List<Future<?>> fs = new ArrayList<>();
        for (int i = 0; i < 50; i++) {
            final int n = i;
            fs.add(ex.submit(() -> {
                go.await();
                try { if (s.withdraw("A", "w" + n, 10)) ok.incrementAndGet(); } catch (InsufficientFundsException e) { rejected.incrementAndGet(); }
                return null;
            }));
        }
        go.countDown();
        for (Future<?> f : fs) f.get(20, TimeUnit.SECONDS);
        ex.shutdownNow();
        assertEquals(10, ok.get());
        assertEquals(40, rejected.get());
        assertEquals(0, s.balance("A"));
        assertEquals(12, s.events("A").size());
    }
}
'''}, {
J + "account/EventType.java": "package com.example.demo.account;\n\npublic enum EventType { OPENED, DEPOSITED, WITHDRAWN }\n",
J + "account/AccountEvent.java": "package com.example.demo.account;\n\npublic record AccountEvent(String eventId, String accountId, EventType type, long amount) {}\n",
J + "account/InsufficientFundsException.java": "package com.example.demo.account;\n\npublic class InsufficientFundsException extends RuntimeException {\n    public InsufficientFundsException(String message) { super(message); }\n}\n",
J + "account/AccountNotFoundException.java": "package com.example.demo.account;\n\npublic class AccountNotFoundException extends RuntimeException {\n    public AccountNotFoundException(String message) { super(message); }\n}\n",
J + "account/AccountService.java": r'''package com.example.demo.account;

import java.util.*;
import org.springframework.stereotype.Service;

@Service
public class AccountService {
    private final Map<String, List<AccountEvent>> streams = new HashMap<>();
    private final Set<String> seen = new HashSet<>();

    private static void nonBlank(String s, String what) {
        if (s == null || s.isBlank()) throw new IllegalArgumentException(what + " must not be blank");
    }

    private List<AccountEvent> stream(String id) {
        List<AccountEvent> l = streams.get(id);
        if (l == null) throw new AccountNotFoundException("unknown account " + id);
        return l;
    }

    public synchronized boolean open(String accountId, String eventId) {
        if (eventId != null && seen.contains(eventId)) return false;
        nonBlank(accountId, "accountId"); nonBlank(eventId, "eventId");
        if (streams.containsKey(accountId)) throw new IllegalStateException("already open");
        List<AccountEvent> l = new ArrayList<>();
        l.add(new AccountEvent(eventId, accountId, EventType.OPENED, 0));
        streams.put(accountId, l);
        seen.add(eventId);
        return true;
    }

    public synchronized boolean deposit(String accountId, String eventId, long amount) {
        return append(accountId, eventId, amount, EventType.DEPOSITED);
    }

    public synchronized boolean withdraw(String accountId, String eventId, long amount) {
        return append(accountId, eventId, amount, EventType.WITHDRAWN);
    }

    private boolean append(String accountId, String eventId, long amount, EventType type) {
        if (eventId != null && seen.contains(eventId)) return false;
        nonBlank(accountId, "accountId"); nonBlank(eventId, "eventId");
        if (amount <= 0) throw new IllegalArgumentException("amount must be > 0");
        List<AccountEvent> l = stream(accountId);
        if (type == EventType.WITHDRAWN && replay(l) < amount) throw new InsufficientFundsException("insufficient funds");
        l.add(new AccountEvent(eventId, accountId, type, amount));
        seen.add(eventId);
        return true;
    }

    public synchronized long balance(String accountId) { return replay(stream(accountId)); }

    public synchronized List<AccountEvent> events(String accountId) { return List.copyOf(stream(accountId)); }

    public synchronized long balanceAt(String accountId, int version) {
        List<AccountEvent> l = stream(accountId);
        if (version < 0 || version > l.size()) throw new IllegalArgumentException("bad version");
        return replay(l.subList(0, version));
    }

    public static long replay(List<AccountEvent> events) {
        long bal = 0;
        boolean first = true;
        for (AccountEvent e : events) {
            if (first && e.type() != EventType.OPENED) throw new IllegalStateException("stream must start with OPENED");
            if (!first && e.type() == EventType.OPENED) throw new IllegalStateException("already opened");
            first = false;
            switch (e.type()) {
                case DEPOSITED -> bal += e.amount();
                case WITHDRAWN -> bal -= e.amount();
                default -> { }
            }
            if (bal < 0) throw new IllegalStateException("negative balance");
        }
        return bal;
    }
}
'''})

# ================================================================ csv_import_service
CUSTOMER = '''package com.example.demo.customer;

import jakarta.persistence.*;

@Entity
@Table(name = "customers")
public class Customer {
    @Id @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;
    @Column(nullable = false)
    private String name;
    @Column(nullable = false, unique = true)
    private String email;
    @Column(nullable = false)
    private int age;

    protected Customer() {}

    public Customer(String name, String email, int age) { this.name = name; this.email = email; this.age = age; }

    public Long getId() { return id; }
    public String getName() { return name; }
    public String getEmail() { return email; }
    public int getAge() { return age; }
}
'''
CREPO = '''package com.example.demo.customer;

import org.springframework.data.jpa.repository.JpaRepository;

public interface CustomerRepository extends JpaRepository<Customer, Long> {
    boolean existsByEmail(String email);
}
'''
task("csv_import_service", "CSV parser and transactional customer import with error report", 5, COMMON + r'''
Implement a CSV import feature in package `com.example.demo.customer`. The JPA entity `Customer(name, email, age)` and `CustomerRepository` (with `boolean existsByEmail(String)`) are given; do not rewrite them.

1. `public class CsvParser` with `public static List<List<String>> parse(String text)` (RFC 4180 style):
   - Fields are separated by `,`; records end with `\n`, `\r\n` or `\r`.
   - A field may be wrapped in double quotes; inside quotes commas and line breaks are literal and `""` is an escaped double quote. Whitespace is preserved exactly (no trimming).
   - A trailing line break at the end of the text does not create an extra record. Completely empty lines (no characters at all) are skipped. An empty field such as in `a,,b` or a trailing `a,` yields an empty string.
   - An unterminated quoted field throws `IllegalArgumentException`.
2. `public record RowError(int row, String message)` and `public record ImportReport(int total, int imported, List<RowError> errors)`.
3. `@Service public class CustomerImportService` (constructor takes `CustomerRepository`) with `@Transactional public ImportReport importCsv(String csv, boolean atomic)`:
   - The first record is a header that must contain the columns `name`, `email`, `age` (case-insensitive, after trimming, in any order, extra columns allowed and ignored). If the csv has no records or a required column is missing, throw `IllegalArgumentException` and save nothing.
   - Each following record is a data row, numbered from 1 (the header is not counted; a quoted field containing a line break is still one row). `total` is the number of data rows.
   - A row is invalid (one `RowError(row, nonEmptyMessage)` per invalid row, reported in row order, only the first problem per row) when: its field count differs from the header's; `name` is blank after trimming; `email` (trimmed) does not match `^[^@\s]+@[^@\s]+\.[^@\s]+$`; `age` (trimmed) is not an integer in 0..150; or its email (compared case-insensitively) already exists in the database or appeared in an earlier VALID row of the same file.
   - Valid rows are stored with trimmed name and trimmed, lower-cased email.
   - `atomic == true`: if any row is invalid, nothing at all is stored and `imported` is 0 (all-or-nothing). `atomic == false`: all valid rows are stored and the invalid ones are only reported. `imported` is the number of rows actually stored.
''', "com.example.demo.customer.CsvImportTest",
{J + "customer/Customer.java": CUSTOMER, J + "customer/CustomerRepository.java": CREPO}, {
T + "customer/CsvImportTest.java": r'''package com.example.demo.customer;

import static org.junit.jupiter.api.Assertions.*;

import java.util.List;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest
class CsvImportTest {
    @Autowired CustomerImportService svc;
    @Autowired CustomerRepository repo;

    @BeforeEach void clean() { repo.deleteAll(); }

    @Test void parserBasics() {
        assertEquals(List.of(List.of("a", "b", "c"), List.of("1", "2", "3")), CsvParser.parse("a,b,c\n1,2,3\n"));
        assertEquals(List.of(List.of("a", "", "c"), List.of("x", "")), CsvParser.parse("a,,c\r\nx,"));
        assertEquals(List.of(List.of("a"), List.of("b")), CsvParser.parse("a\n\n\nb\r\n\r\n"));
        assertEquals(List.of(), CsvParser.parse(""));
        assertEquals(List.of(List.of(" a ", "b ")), CsvParser.parse(" a ,b "));
        assertEquals(List.of(List.of("a"), List.of("b")), CsvParser.parse("a\rb"));
    }

    @Test void parserQuotesAndEscapes() {
        assertEquals(List.of(List.of("Smith, John", "say \"hi\"", "")), CsvParser.parse("\"Smith, John\",\"say \"\"hi\"\"\",\"\""));
        assertEquals(List.of(List.of("line1\nline2", "x"), List.of("y", "z")), CsvParser.parse("\"line1\nline2\",x\ny,z"));
        assertEquals(List.of(List.of("a\r\nb")), CsvParser.parse("\"a\r\nb\"\r\n"));
    }

    @Test void parserUnterminatedQuoteFails() {
        assertThrows(IllegalArgumentException.class, () -> CsvParser.parse("a,\"oops\nb,c"));
    }

    @Test void importsValidRowsWithNormalization() {
        ImportReport r = svc.importCsv("Email, NAME ,age,ignored\n Bob@Example.com ,\"Doe, Bob\", 42 ,x\nal@x.org,Al,0,y\n", true);
        assertEquals(2, r.total());
        assertEquals(2, r.imported());
        assertTrue(r.errors().isEmpty());
        assertEquals(2, repo.count());
        Customer bob = repo.findAll().stream().filter(c -> c.getEmail().equals("bob@example.com")).findFirst().orElseThrow();
        assertEquals("Doe, Bob", bob.getName());
        assertEquals(42, bob.getAge());
    }

    @Test void reportsErrorsPerRowNonAtomic() {
        String csv = "name,email,age\n"
            + "Ok One,one@x.com,30\n"            // 1 ok
            + ",blank@x.com,30\n"                // 2 blank name
            + "Bad Mail,not-an-email,30\n"       // 3 bad email
            + "Old,old@x.com,151\n"              // 4 age out of range
            + "Neg,neg@x.com,-1\n"               // 5 negative age
            + "Txt,txt@x.com,abc\n"              // 6 non numeric age
            + "Short,short@x.com\n"              // 7 wrong field count
            + "Dup,ONE@x.com,20\n"               // 8 duplicate of row 1 (case-insens.)
            + "\"Multi\nLine\",multi@x.com,50\n" // 9 ok, spans two physical lines
            + "Last,last@x.com,150\n";           // 10 ok (boundary)
        ImportReport r = svc.importCsv(csv, false);
        assertEquals(10, r.total());
        assertEquals(3, r.imported());
        assertEquals(List.of(2, 3, 4, 5, 6, 7, 8), r.errors().stream().map(RowError::row).toList());
        r.errors().forEach(e -> assertFalse(e.message() == null || e.message().isBlank()));
        assertEquals(3, repo.count());
        assertTrue(repo.existsByEmail("multi@x.com"));
        assertFalse(repo.existsByEmail("blank@x.com"));
    }

    @Test void atomicModeStoresNothingWhenAnyRowInvalid() {
        ImportReport r = svc.importCsv("name,email,age\nA,a@x.com,1\nB,b@x.com,x\nC,c@x.com,3\n", true);
        assertEquals(3, r.total());
        assertEquals(0, r.imported());
        assertEquals(1, r.errors().size());
        assertEquals(2, r.errors().get(0).row());
        assertEquals(0, repo.count());
    }

    @Test void atomicModeStoresEverythingWhenAllValid() {
        ImportReport r = svc.importCsv("name,email,age\nA,a@x.com,1\nC,c@x.com,3\n", true);
        assertEquals(2, r.imported());
        assertEquals(2, repo.count());
    }

    @Test void duplicatesAgainstDatabaseAndWithinFile() {
        repo.save(new Customer("Existing", "taken@x.com", 40));
        ImportReport r = svc.importCsv("name,email,age\nA,TAKEN@x.com,1\nB,new@x.com,2\nC,New@x.com,3\n", false);
        assertEquals(3, r.total());
        assertEquals(1, r.imported());
        assertEquals(List.of(1, 3), r.errors().stream().map(RowError::row).toList());
        assertEquals(2, repo.count());
    }

    @Test void invalidRowDoesNotReserveItsEmail() {
        ImportReport r = svc.importCsv("name,email,age\n,a@x.com,1\nB,a@x.com,2\n", false);
        assertEquals(1, r.imported());
        assertEquals(1, r.errors().size());
        assertEquals(1, r.errors().get(0).row());
    }

    @Test void headerProblemsThrowAndStoreNothing() {
        assertThrows(IllegalArgumentException.class, () -> svc.importCsv("", false));
        assertThrows(IllegalArgumentException.class, () -> svc.importCsv("name,email\nA,a@x.com\n", false));
        assertEquals(0, repo.count());
        ImportReport r = svc.importCsv("name,email,age\n", true);
        assertEquals(0, r.total());
        assertEquals(0, r.imported());
        assertTrue(r.errors().isEmpty());
    }
}
'''}, {
J + "customer/CsvParser.java": r'''package com.example.demo.customer;

import java.util.ArrayList;
import java.util.List;

public class CsvParser {
    public static List<List<String>> parse(String text) {
        List<List<String>> out = new ArrayList<>();
        List<String> row = new ArrayList<>();
        StringBuilder f = new StringBuilder();
        boolean inQ = false, any = false;
        int n = text.length();
        for (int i = 0; i < n; i++) {
            char c = text.charAt(i);
            if (inQ) {
                if (c == '"') {
                    if (i + 1 < n && text.charAt(i + 1) == '"') { f.append('"'); i++; } else inQ = false;
                } else f.append(c);
            } else if (c == '"') { inQ = true; any = true; }
            else if (c == ',') { row.add(f.toString()); f.setLength(0); any = true; }
            else if (c == '\r' || c == '\n') {
                if (c == '\r' && i + 1 < n && text.charAt(i + 1) == '\n') i++;
                if (any) { row.add(f.toString()); out.add(row); }
                row = new ArrayList<>(); f.setLength(0); any = false;
            } else { f.append(c); any = true; }
        }
        if (inQ) throw new IllegalArgumentException("unterminated quoted field");
        if (any) { row.add(f.toString()); out.add(row); }
        return out;
    }
}
''',
J + "customer/RowError.java": "package com.example.demo.customer;\n\npublic record RowError(int row, String message) {}\n",
J + "customer/ImportReport.java": "package com.example.demo.customer;\n\nimport java.util.List;\n\npublic record ImportReport(int total, int imported, List<RowError> errors) {}\n",
J + "customer/CustomerImportService.java": r'''package com.example.demo.customer;

import java.util.*;
import java.util.regex.Pattern;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class CustomerImportService {
    private static final Pattern EMAIL = Pattern.compile("^[^@\\s]+@[^@\\s]+\\.[^@\\s]+$");
    private final CustomerRepository repo;

    public CustomerImportService(CustomerRepository repo) { this.repo = repo; }

    @Transactional
    public ImportReport importCsv(String csv, boolean atomic) {
        List<List<String>> recs = CsvParser.parse(csv == null ? "" : csv);
        if (recs.isEmpty()) throw new IllegalArgumentException("missing header");
        List<String> header = recs.get(0).stream().map(h -> h.trim().toLowerCase()).toList();
        int iName = header.indexOf("name"), iEmail = header.indexOf("email"), iAge = header.indexOf("age");
        if (iName < 0 || iEmail < 0 || iAge < 0) throw new IllegalArgumentException("missing required column");
        List<RowError> errors = new ArrayList<>();
        List<Customer> valid = new ArrayList<>();
        Set<String> seen = new HashSet<>();
        for (int r = 1; r < recs.size(); r++) {
            List<String> f = recs.get(r);
            String err = null;
            String name = null, email = null;
            int age = 0;
            if (f.size() != header.size()) err = "wrong number of fields";
            else {
                name = f.get(iName).trim();
                email = f.get(iEmail).trim().toLowerCase();
                if (name.isEmpty()) err = "name is blank";
                else if (!EMAIL.matcher(email).matches()) err = "invalid email";
                else {
                    try { age = Integer.parseInt(f.get(iAge).trim()); } catch (NumberFormatException e) { err = "age is not an integer"; }
                    if (err == null && (age < 0 || age > 150)) err = "age out of range";
                    if (err == null && (seen.contains(email) || repo.existsByEmail(email))) err = "duplicate email";
                }
            }
            if (err != null) errors.add(new RowError(r, err));
            else { seen.add(email); valid.add(new Customer(name, email, age)); }
        }
        int total = recs.size() - 1;
        if (atomic && !errors.isEmpty()) return new ImportReport(total, 0, errors);
        repo.saveAll(valid);
        return new ImportReport(total, valid.size(), errors);
    }
}
'''})

# ================================================================ cache_ttl_service
task("cache_ttl_service", "Thread-safe TTL + LRU cache with stats and memoizing decorator", 5, COMMON + r'''
Implement an in-memory cache in package `com.example.demo.cache` (plain Java, thread-safe, no Spring beans needed).

1. `public record CacheStats(long hits, long misses, long evictions)`.
2. `public class TtlLruCache<K, V>` with constructor `TtlLruCache(int maxSize, java.time.Duration ttl, java.time.Clock clock)` (`IllegalArgumentException` if `maxSize <= 0`, ttl null/zero/negative, or clock null):
   - An entry created/overwritten at time `t` is expired as soon as `clock.millis() - t >= ttl.toMillis()` (so it is still valid 1 ms before the ttl elapses, and expired exactly at the ttl).
   - `V get(K key)`: returns the value, or `null` if absent or expired (expired entries are removed). A found entry counts one hit and becomes the most recently used; absent/expired counts one miss. A `get` does NOT extend the ttl.
   - `void put(K key, V value)`: null key or value -> `NullPointerException`. Stores the value with a fresh ttl and makes it the most recently used. After inserting, first drop every expired entry (these removals are NOT counted as evictions), then while `size > maxSize` evict the least recently used entry, counting each as one eviction.
   - `V computeIfAbsent(K key, java.util.function.Function<K, V> loader)`: if a valid entry exists, return it (one hit, refresh recency). Otherwise count one miss, call the loader, store the result (like `put`) and return it; if the loader returns null nothing is stored and null is returned. The loader must be invoked at most once for concurrent callers of the same missing key (other callers wait and then see the stored value).
   - `void invalidate(K key)` removes the entry (no stats change); `void clear()` removes everything (stats unchanged).
   - `int size()` returns the number of non-expired entries (dropping expired ones first).
   - `CacheStats stats()` returns a consistent snapshot of hits, misses and evictions.
3. `public final class CachingDecorator` with `public static <K, V> java.util.function.Function<K, V> memoize(java.util.function.Function<K, V> loader, TtlLruCache<K, V> cache)` returning a function that serves values through `cache.computeIfAbsent(key, loader)` (a `@Cacheable`-like wrapper). Null loader or cache -> `NullPointerException`.
''', "com.example.demo.cache.TtlLruCacheTest", {}, {
T + "cache/TtlLruCacheTest.java": r'''package com.example.demo.cache;

import static org.junit.jupiter.api.Assertions.*;

import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneId;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.*;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.function.Function;
import org.junit.jupiter.api.Test;

class TtlLruCacheTest {
    static class MutableClock extends Clock {
        private volatile Instant now = Instant.parse("2024-01-01T00:00:00Z");
        void advance(long ms) { now = now.plusMillis(ms); }
        @Override public ZoneId getZone() { return ZoneId.of("UTC"); }
        @Override public Clock withZone(ZoneId z) { return this; }
        @Override public Instant instant() { return now; }
    }

    @Test void ttlBoundary() {
        MutableClock c = new MutableClock();
        TtlLruCache<String, Integer> cache = new TtlLruCache<>(10, Duration.ofMillis(1000), c);
        cache.put("a", 1);
        c.advance(999);
        assertEquals(1, cache.get("a"));
        c.advance(1);
        assertNull(cache.get("a"));
        assertEquals(0, cache.size());
    }

    @Test void getDoesNotExtendTtlButPutDoes() {
        MutableClock c = new MutableClock();
        TtlLruCache<String, Integer> cache = new TtlLruCache<>(10, Duration.ofMillis(1000), c);
        cache.put("a", 1);
        c.advance(600);
        assertEquals(1, cache.get("a"));
        c.advance(400);
        assertNull(cache.get("a"));
        cache.put("b", 1);
        c.advance(600);
        cache.put("b", 2);
        c.advance(600);
        assertEquals(2, cache.get("b"));
        c.advance(400);
        assertNull(cache.get("b"));
    }

    @Test void lruEvictionHonoursRecentUse() {
        MutableClock c = new MutableClock();
        TtlLruCache<String, Integer> cache = new TtlLruCache<>(3, Duration.ofHours(1), c);
        cache.put("a", 1); cache.put("b", 2); cache.put("c", 3);
        assertEquals(1, cache.get("a"));          // a is now most recent; b is LRU
        cache.put("d", 4);                         // evicts b
        assertNull(cache.get("b"));
        assertEquals(1, cache.get("a"));
        assertEquals(3, cache.get("c"));
        assertEquals(4, cache.get("d"));
        cache.put("c", 33);                        // overwrite refreshes recency; order is now a, d, c
        cache.put("e", 5);                         // evicts a
        assertNull(cache.get("a"));
        assertEquals(33, cache.get("c"));
        assertEquals(3, cache.size());
        assertEquals(2, cache.stats().evictions());
    }

    @Test void expiredEntriesAreDroppedBeforeEvictingLive() {
        MutableClock c = new MutableClock();
        TtlLruCache<String, Integer> cache = new TtlLruCache<>(2, Duration.ofMillis(100), c);
        cache.put("a", 1); cache.put("b", 2);
        c.advance(100);
        cache.put("c", 3);
        assertEquals(1, cache.size());
        assertEquals(0, cache.stats().evictions());
        assertEquals(3, cache.get("c"));
        cache.put("d", 4);
        c.advance(50);
        cache.put("e", 5);     // c expired? c is 50ms old -> live; d, e, c over capacity 2 -> evict LRU = c
        assertEquals(1, cache.stats().evictions());
    }

    @Test void statsCountHitsAndMisses() {
        MutableClock c = new MutableClock();
        TtlLruCache<String, String> cache = new TtlLruCache<>(5, Duration.ofSeconds(1), c);
        assertNull(cache.get("x"));
        cache.put("x", "1");
        cache.get("x"); cache.get("x");
        c.advance(1000);
        assertNull(cache.get("x"));
        assertEquals(new CacheStats(2, 2, 0), cache.stats());
        cache.invalidate("nope");
        cache.put("y", "2");
        cache.invalidate("y");
        assertNull(cache.get("y"));
        assertEquals(new CacheStats(2, 3, 0), cache.stats());
        cache.put("z", "3");
        cache.clear();
        assertEquals(0, cache.size());
        assertEquals(new CacheStats(2, 3, 0), cache.stats());
    }

    @Test void computeIfAbsentSemantics() {
        MutableClock c = new MutableClock();
        TtlLruCache<String, Integer> cache = new TtlLruCache<>(5, Duration.ofSeconds(1), c);
        AtomicInteger calls = new AtomicInteger();
        Function<String, Integer> loader = k -> { calls.incrementAndGet(); return k.length(); };
        assertEquals(3, cache.computeIfAbsent("abc", loader));
        assertEquals(3, cache.computeIfAbsent("abc", loader));
        assertEquals(1, calls.get());
        assertNull(cache.computeIfAbsent("nul", k -> null));
        assertEquals(1, cache.size());
        assertEquals(5, cache.computeIfAbsent("nul", k -> 5));
        c.advance(1000);
        assertEquals(3, cache.computeIfAbsent("abc", loader));
        assertEquals(2, calls.get());
        assertEquals(new CacheStats(1, 4, 0), cache.stats());
    }

    @Test void invalidArgumentsAndNulls() {
        MutableClock c = new MutableClock();
        assertThrows(IllegalArgumentException.class, () -> new TtlLruCache<String, String>(0, Duration.ofSeconds(1), c));
        assertThrows(IllegalArgumentException.class, () -> new TtlLruCache<String, String>(1, Duration.ZERO, c));
        assertThrows(IllegalArgumentException.class, () -> new TtlLruCache<String, String>(1, Duration.ofSeconds(-1), c));
        assertThrows(IllegalArgumentException.class, () -> new TtlLruCache<String, String>(1, null, c));
        assertThrows(IllegalArgumentException.class, () -> new TtlLruCache<String, String>(1, Duration.ofSeconds(1), null));
        TtlLruCache<String, String> cache = new TtlLruCache<>(1, Duration.ofSeconds(1), c);
        assertThrows(NullPointerException.class, () -> cache.put(null, "v"));
        assertThrows(NullPointerException.class, () -> cache.put("k", null));
    }

    @Test void memoizeDecorator() {
        MutableClock c = new MutableClock();
        TtlLruCache<Integer, Integer> cache = new TtlLruCache<>(2, Duration.ofSeconds(10), c);
        AtomicInteger calls = new AtomicInteger();
        Function<Integer, Integer> square = CachingDecorator.memoize(k -> { calls.incrementAndGet(); return k * k; }, cache);
        assertEquals(9, square.apply(3));
        assertEquals(9, square.apply(3));
        assertEquals(16, square.apply(4));
        assertEquals(25, square.apply(5));   // evicts 3
        assertEquals(9, square.apply(3));
        assertEquals(4, calls.get());
        assertThrows(NullPointerException.class, () -> CachingDecorator.memoize(null, cache));
        assertThrows(NullPointerException.class, () -> CachingDecorator.memoize(k -> k, null));
    }

    @Test void concurrentLoaderRunsOnceAndStatsAreConsistent() throws Exception {
        MutableClock c = new MutableClock();
        TtlLruCache<String, Integer> cache = new TtlLruCache<>(10, Duration.ofMinutes(1), c);
        AtomicInteger calls = new AtomicInteger();
        ExecutorService ex = Executors.newFixedThreadPool(16);
        CountDownLatch go = new CountDownLatch(1);
        List<Future<Integer>> fs = new ArrayList<>();
        for (int i = 0; i < 32; i++) fs.add(ex.submit(() -> {
            go.await();
            return cache.computeIfAbsent("k", k -> { calls.incrementAndGet(); try { Thread.sleep(50); } catch (InterruptedException e) { } return 7; });
        }));
        go.countDown();
        for (Future<Integer> f : fs) assertEquals(7, f.get(20, TimeUnit.SECONDS));
        ex.shutdownNow();
        assertEquals(1, calls.get());
        CacheStats s = cache.stats();
        assertEquals(1, s.misses());
        assertEquals(31, s.hits());
    }

    @Test void concurrentPutGetKeepsSizeBounded() throws Exception {
        MutableClock c = new MutableClock();
        TtlLruCache<Integer, Integer> cache = new TtlLruCache<>(50, Duration.ofMinutes(1), c);
        ExecutorService ex = Executors.newFixedThreadPool(8);
        List<Future<?>> fs = new ArrayList<>();
        for (int t = 0; t < 8; t++) {
            final int base = t * 1000;
            fs.add(ex.submit(() -> { for (int i = 0; i < 2000; i++) { cache.put(base + i, i); cache.get(base + i / 2); } return null; }));
        }
        for (Future<?> f : fs) f.get(30, TimeUnit.SECONDS);
        ex.shutdownNow();
        assertEquals(50, cache.size());
        CacheStats s = cache.stats();
        assertEquals(16000 - 50, s.evictions());
        assertEquals(16000, s.hits() + s.misses());
    }
}
'''}, {
J + "cache/CacheStats.java": "package com.example.demo.cache;\n\npublic record CacheStats(long hits, long misses, long evictions) {}\n",
J + "cache/TtlLruCache.java": r'''package com.example.demo.cache;

import java.time.Clock;
import java.time.Duration;
import java.util.Iterator;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.Objects;
import java.util.function.Function;

public class TtlLruCache<K, V> {
    private record Entry<V>(V value, long createdAt) {}

    private final int maxSize;
    private final long ttlMillis;
    private final Clock clock;
    private final LinkedHashMap<K, Entry<V>> map = new LinkedHashMap<>(16, 0.75f, true);
    private long hits, misses, evictions;

    public TtlLruCache(int maxSize, Duration ttl, Clock clock) {
        if (maxSize <= 0 || ttl == null || ttl.isZero() || ttl.isNegative() || clock == null) throw new IllegalArgumentException("invalid arguments");
        this.maxSize = maxSize;
        this.ttlMillis = ttl.toMillis();
        this.clock = clock;
    }

    private boolean expired(Entry<V> e, long now) { return now - e.createdAt() >= ttlMillis; }

    private void dropExpired(long now) {
        for (Iterator<Map.Entry<K, Entry<V>>> it = map.entrySet().iterator(); it.hasNext(); ) {
            if (expired(it.next().getValue(), now)) it.remove();
        }
    }

    public synchronized V get(K key) {
        Entry<V> e = map.get(key);
        long now = clock.millis();
        if (e == null) { misses++; return null; }
        if (expired(e, now)) { map.remove(key); misses++; return null; }
        hits++;
        return e.value();
    }

    public synchronized void put(K key, V value) {
        Objects.requireNonNull(key); Objects.requireNonNull(value);
        long now = clock.millis();
        map.put(key, new Entry<>(value, now));
        dropExpired(now);
        while (map.size() > maxSize) {
            Iterator<K> it = map.keySet().iterator();
            it.next();
            it.remove();
            evictions++;
        }
    }

    public synchronized V computeIfAbsent(K key, Function<K, V> loader) {
        Objects.requireNonNull(key); Objects.requireNonNull(loader);
        Entry<V> e = map.get(key);
        long now = clock.millis();
        if (e != null && !expired(e, now)) { hits++; return e.value(); }
        if (e != null) map.remove(key);
        misses++;
        V v = loader.apply(key);
        if (v != null) put(key, v);
        return v;
    }

    public synchronized void invalidate(K key) { map.remove(key); }

    public synchronized void clear() { map.clear(); }

    public synchronized int size() { dropExpired(clock.millis()); return map.size(); }

    public synchronized CacheStats stats() { return new CacheStats(hits, misses, evictions); }
}
''',
J + "cache/CachingDecorator.java": r'''package com.example.demo.cache;

import java.util.Objects;
import java.util.function.Function;

public final class CachingDecorator {
    private CachingDecorator() {}

    public static <K, V> Function<K, V> memoize(Function<K, V> loader, TtlLruCache<K, V> cache) {
        Objects.requireNonNull(loader); Objects.requireNonNull(cache);
        return k -> cache.computeIfAbsent(k, loader);
    }
}
'''})

for t in TASKS:
    d = os.path.join(HERE, "tasks", t["id"])
    os.makedirs(d, exist_ok=True)
    with open(os.path.join(d, "task.json"), "w") as f:
        json.dump(t, f, indent=2, ensure_ascii=False)
print("wrote", len(TASKS), "tasks")
