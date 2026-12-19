#!/usr/bin/env python3
"""Generates tasks/<id>/task.json. Run: python3 build_tasks.py"""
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

# ---------------------------------------------------------------- 1
task("discount_service", "Discount service with tiers and coupons", 1, COMMON + r'''
Create a Spring `@Service` class `com.example.demo.service.DiscountService` (file src/main/java/com/example/demo/service/DiscountService.java) with a public no-arg-constructible, stateless implementation of:

    public BigDecimal calculateTotal(BigDecimal subtotal, String couponCode)

Rules, applied in this order:
1. If `subtotal` is null or negative, throw `IllegalArgumentException`.
2. Coupon handling: `couponCode` may be null or blank (no coupon). Otherwise it is trimmed and compared case-insensitively against the known codes `SAVE10`, `FLAT20`, `FREESHIP`. Any other non-blank code throws `IllegalArgumentException`.
3. Tier discount based on the original subtotal: subtotal >= 1000 gives 15% off; subtotal >= 500 gives 10% off; subtotal >= 100 gives 5% off; otherwise 0%.
4. Coupon applied AFTER the tier discount: `SAVE10` takes a further 10% off the already tier-discounted amount; `FLAT20` subtracts 20.00 from the tier-discounted amount, never going below 0; `FREESHIP` has no effect on the amount.
5. Do all arithmetic without intermediate rounding, then round only the final result to exactly 2 decimal places using `RoundingMode.HALF_UP` (the returned BigDecimal must have scale 2, e.g. `new BigDecimal("95.00")`).

No Spring context is needed to use the class: tests instantiate it with `new DiscountService()`.
''', "com.example.demo.service.DiscountServiceTest", {}, {
T + "service/DiscountServiceTest.java": r'''package com.example.demo.service;

import static org.junit.jupiter.api.Assertions.*;
import java.math.BigDecimal;
import org.junit.jupiter.api.Test;

class DiscountServiceTest {
    private final DiscountService s = new DiscountService();
    private static BigDecimal b(String v) { return new BigDecimal(v); }

    @Test void noDiscountBelowThreshold() { assertEquals(b("50.00"), s.calculateTotal(b("50"), null)); }
    @Test void zeroSubtotal() { assertEquals(b("0.00"), s.calculateTotal(b("0"), "")); }
    @Test void tier5() { assertEquals(b("95.00"), s.calculateTotal(b("100"), null)); }
    @Test void justBelowTier5() { assertEquals(b("99.99"), s.calculateTotal(b("99.99"), null)); }
    @Test void tier5Rounding() { assertEquals(b("95.10"), s.calculateTotal(b("100.10"), "  ")); }
    @Test void justBelowTier10() { assertEquals(b("474.99"), s.calculateTotal(b("499.99"), null)); }
    @Test void tier10() { assertEquals(b("450.00"), s.calculateTotal(b("500"), null)); }
    @Test void tier15() { assertEquals(b("850.00"), s.calculateTotal(b("1000"), null)); }
    @Test void save10AfterTier() { assertEquals(b("171.00"), s.calculateTotal(b("200"), "SAVE10")); }
    @Test void save10CaseInsensitiveAndTrim() { assertEquals(b("171.00"), s.calculateTotal(b("200"), " save10 ")); }
    @Test void save10RoundsOnlyAtEnd() { assertEquals(b("30.00"), s.calculateTotal(b("33.33"), "SAVE10")); }
    @Test void flat20AfterTier() { assertEquals(b("75.00"), s.calculateTotal(b("100"), "FLAT20")); }
    @Test void flat20FloorsAtZero() { assertEquals(b("0.00"), s.calculateTotal(b("10"), "flat20")); }
    @Test void freeshipNoEffect() { assertEquals(b("450.00"), s.calculateTotal(b("500"), "FreeShip")); }
    @Test void unknownCoupon() { assertThrows(IllegalArgumentException.class, () -> s.calculateTotal(b("100"), "BOGUS")); }
    @Test void negativeSubtotal() { assertThrows(IllegalArgumentException.class, () -> s.calculateTotal(b("-1"), null)); }
    @Test void nullSubtotal() { assertThrows(IllegalArgumentException.class, () -> s.calculateTotal(null, null)); }
    @Test void unknownCouponEvenOnSmallAmount() { assertThrows(IllegalArgumentException.class, () -> s.calculateTotal(b("1"), "NOPE")); }
}
'''}, {
J + "service/DiscountService.java": r'''package com.example.demo.service;

import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.Set;
import org.springframework.stereotype.Service;

@Service
public class DiscountService {
    private static final Set<String> COUPONS = Set.of("SAVE10", "FLAT20", "FREESHIP");

    public BigDecimal calculateTotal(BigDecimal subtotal, String couponCode) {
        if (subtotal == null || subtotal.signum() < 0) {
            throw new IllegalArgumentException("subtotal must be non-negative");
        }
        String code = couponCode == null ? "" : couponCode.trim().toUpperCase();
        if (!code.isEmpty() && !COUPONS.contains(code)) {
            throw new IllegalArgumentException("unknown coupon: " + couponCode);
        }
        BigDecimal rate;
        if (subtotal.compareTo(new BigDecimal("1000")) >= 0) rate = new BigDecimal("0.15");
        else if (subtotal.compareTo(new BigDecimal("500")) >= 0) rate = new BigDecimal("0.10");
        else if (subtotal.compareTo(new BigDecimal("100")) >= 0) rate = new BigDecimal("0.05");
        else rate = BigDecimal.ZERO;
        BigDecimal total = subtotal.multiply(BigDecimal.ONE.subtract(rate));
        if (code.equals("SAVE10")) {
            total = total.multiply(new BigDecimal("0.90"));
        } else if (code.equals("FLAT20")) {
            total = total.subtract(new BigDecimal("20.00")).max(BigDecimal.ZERO);
        }
        return total.setScale(2, RoundingMode.HALF_UP);
    }
}
'''})

# ---------------------------------------------------------------- 2
task("book_crud", "Book CRUD REST API with JPA and validation", 2, COMMON + r'''
Build a CRUD REST API for books.

1. JPA entity `com.example.demo.model.Book` (src/main/java/com/example/demo/model/Book.java) with a public no-arg constructor, getters and setters, and fields:
   - `Long id` (generated primary key, IDENTITY)
   - `String title` (Bean Validation: `@NotBlank`)
   - `String author` (`@NotBlank`)
   - `BigDecimal price` (`@NotNull` and `@Positive`)
2. `com.example.demo.repository.BookRepository` extends `JpaRepository<Book, Long>`.
3. `@RestController` `com.example.demo.controller.BookController` mapped at `/api/books`, using the entity directly as request/response body (JSON fields: `id`, `title`, `author`, `price`):
   - `POST /api/books` : body is validated with `@Valid`; returns 201 with the saved book (including generated `id`). Any `id` sent in the request body is ignored. Invalid body -> 400.
   - `GET /api/books` : 200 with a JSON array of all books.
   - `GET /api/books/{id}` : 200 with the book, or 404 if it does not exist.
   - `PUT /api/books/{id}` : validated full update of title, author, price; 200 with the updated book; 404 if the id does not exist (404 takes precedence only when the body is valid; an invalid body is 400); the id in the path is the one kept.
   - `DELETE /api/books/{id}` : 204 on success, 404 if it does not exist.
   Error responses need no particular body, only the status code.
''', "com.example.demo.controller.BookControllerTest", {}, {
T + "controller/BookControllerTest.java": r'''package com.example.demo.controller;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.*;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;
import static org.junit.jupiter.api.Assertions.*;

import com.example.demo.repository.BookRepository;
import com.jayway.jsonpath.JsonPath;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.MediaType;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class BookControllerTest {
    @Autowired MockMvc mvc;
    @Autowired BookRepository repo;

    @BeforeEach void clean() { repo.deleteAll(); }

    private long create(String title, String author, String price) throws Exception {
        String body = mvc.perform(post("/api/books").contentType(MediaType.APPLICATION_JSON)
                .content("{\"title\":\"" + title + "\",\"author\":\"" + author + "\",\"price\":" + price + "}"))
                .andExpect(status().isCreated()).andReturn().getResponse().getContentAsString();
        return ((Number) JsonPath.read(body, "$.id")).longValue();
    }

    @Test void createReturns201AndPersists() throws Exception {
        mvc.perform(post("/api/books").contentType(MediaType.APPLICATION_JSON)
                .content("{\"id\":999,\"title\":\"Dune\",\"author\":\"Herbert\",\"price\":12.5}"))
            .andExpect(status().isCreated())
            .andExpect(jsonPath("$.id").isNumber())
            .andExpect(jsonPath("$.title").value("Dune"))
            .andExpect(jsonPath("$.author").value("Herbert"))
            .andExpect(jsonPath("$.price").value(12.5));
        assertEquals(1, repo.count());
        assertTrue(repo.findAll().get(0).getId() != 999L);
    }

    @Test void createBlankTitleIs400() throws Exception {
        mvc.perform(post("/api/books").contentType(MediaType.APPLICATION_JSON)
                .content("{\"title\":\"  \",\"author\":\"A\",\"price\":5}")).andExpect(status().isBadRequest());
        assertEquals(0, repo.count());
    }

    @Test void createMissingAuthorIs400() throws Exception {
        mvc.perform(post("/api/books").contentType(MediaType.APPLICATION_JSON)
                .content("{\"title\":\"T\",\"price\":5}")).andExpect(status().isBadRequest());
    }

    @Test void createNegativePriceIs400() throws Exception {
        mvc.perform(post("/api/books").contentType(MediaType.APPLICATION_JSON)
                .content("{\"title\":\"T\",\"author\":\"A\",\"price\":-1}")).andExpect(status().isBadRequest());
    }

    @Test void createZeroPriceIs400() throws Exception {
        mvc.perform(post("/api/books").contentType(MediaType.APPLICATION_JSON)
                .content("{\"title\":\"T\",\"author\":\"A\",\"price\":0}")).andExpect(status().isBadRequest());
    }

    @Test void createMissingPriceIs400() throws Exception {
        mvc.perform(post("/api/books").contentType(MediaType.APPLICATION_JSON)
                .content("{\"title\":\"T\",\"author\":\"A\"}")).andExpect(status().isBadRequest());
    }

    @Test void getByIdAndNotFound() throws Exception {
        long id = create("Emma", "Austen", "7.25");
        mvc.perform(get("/api/books/" + id)).andExpect(status().isOk())
            .andExpect(jsonPath("$.id").value(id)).andExpect(jsonPath("$.title").value("Emma"))
            .andExpect(jsonPath("$.price").value(7.25));
        mvc.perform(get("/api/books/" + (id + 1000))).andExpect(status().isNotFound());
    }

    @Test void listReturnsAll() throws Exception {
        create("A", "X", "1"); create("B", "Y", "2");
        mvc.perform(get("/api/books")).andExpect(status().isOk())
            .andExpect(jsonPath("$.length()").value(2));
    }

    @Test void updateOk() throws Exception {
        long id = create("Old", "Au", "3");
        mvc.perform(put("/api/books/" + id).contentType(MediaType.APPLICATION_JSON)
                .content("{\"title\":\"New\",\"author\":\"Au2\",\"price\":9.99}"))
            .andExpect(status().isOk()).andExpect(jsonPath("$.id").value(id))
            .andExpect(jsonPath("$.title").value("New"));
        var b = repo.findById(id).orElseThrow();
        assertEquals("New", b.getTitle());
        assertEquals("Au2", b.getAuthor());
        assertEquals(0, new java.math.BigDecimal("9.99").compareTo(b.getPrice()));
        assertEquals(1, repo.count());
    }

    @Test void updateNotFound() throws Exception {
        mvc.perform(put("/api/books/424242").contentType(MediaType.APPLICATION_JSON)
                .content("{\"title\":\"New\",\"author\":\"Au2\",\"price\":9.99}")).andExpect(status().isNotFound());
    }

    @Test void updateInvalidIs400() throws Exception {
        long id = create("Old", "Au", "3");
        mvc.perform(put("/api/books/" + id).contentType(MediaType.APPLICATION_JSON)
                .content("{\"title\":\"\",\"author\":\"Au2\",\"price\":9.99}")).andExpect(status().isBadRequest());
        assertEquals("Old", repo.findById(id).orElseThrow().getTitle());
    }

    @Test void deleteThen404() throws Exception {
        long id = create("Del", "Au", "3");
        mvc.perform(delete("/api/books/" + id)).andExpect(status().isNoContent());
        assertEquals(0, repo.count());
        mvc.perform(delete("/api/books/" + id)).andExpect(status().isNotFound());
        mvc.perform(get("/api/books/" + id)).andExpect(status().isNotFound());
    }
}
'''}, {
J + "model/Book.java": r'''package com.example.demo.model;

import jakarta.persistence.*;
import jakarta.validation.constraints.*;
import java.math.BigDecimal;

@Entity
public class Book {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;
    @NotBlank
    private String title;
    @NotBlank
    private String author;
    @NotNull
    @Positive
    private BigDecimal price;

    public Book() {}
    public Long getId() { return id; }
    public void setId(Long id) { this.id = id; }
    public String getTitle() { return title; }
    public void setTitle(String title) { this.title = title; }
    public String getAuthor() { return author; }
    public void setAuthor(String author) { this.author = author; }
    public BigDecimal getPrice() { return price; }
    public void setPrice(BigDecimal price) { this.price = price; }
}
''',
J + "repository/BookRepository.java": r'''package com.example.demo.repository;

import com.example.demo.model.Book;
import org.springframework.data.jpa.repository.JpaRepository;

public interface BookRepository extends JpaRepository<Book, Long> {}
''',
J + "controller/BookController.java": r'''package com.example.demo.controller;

import com.example.demo.model.Book;
import com.example.demo.repository.BookRepository;
import jakarta.validation.Valid;
import java.util.List;
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.server.ResponseStatusException;

@RestController
@RequestMapping("/api/books")
public class BookController {
    private final BookRepository repo;

    public BookController(BookRepository repo) { this.repo = repo; }

    @PostMapping
    @ResponseStatus(HttpStatus.CREATED)
    public Book create(@Valid @RequestBody Book book) {
        book.setId(null);
        return repo.save(book);
    }

    @GetMapping
    public List<Book> list() { return repo.findAll(); }

    @GetMapping("/{id}")
    public Book get(@PathVariable Long id) {
        return repo.findById(id).orElseThrow(() -> new ResponseStatusException(HttpStatus.NOT_FOUND));
    }

    @PutMapping("/{id}")
    public Book update(@PathVariable Long id, @Valid @RequestBody Book in) {
        Book b = repo.findById(id).orElseThrow(() -> new ResponseStatusException(HttpStatus.NOT_FOUND));
        b.setTitle(in.getTitle());
        b.setAuthor(in.getAuthor());
        b.setPrice(in.getPrice());
        return repo.save(b);
    }

    @DeleteMapping("/{id}")
    @ResponseStatus(HttpStatus.NO_CONTENT)
    public void delete(@PathVariable Long id) {
        if (!repo.existsById(id)) throw new ResponseStatusException(HttpStatus.NOT_FOUND);
        repo.deleteById(id);
    }
}
'''})

# ---------------------------------------------------------------- 3
UC = r'''package com.example.demo.web;

import com.example.demo.dto.UserRequest;
import com.example.demo.exception.NotFoundException;
import jakarta.validation.Valid;
import java.util.Map;
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/api/users")
public class UserController {

    @PostMapping
    @ResponseStatus(HttpStatus.CREATED)
    public Map<String, Object> create(@Valid @RequestBody UserRequest request) {
        return Map.of("id", 1, "name", request.name(), "email", request.email(), "age", request.age());
    }

    @GetMapping("/{id}")
    public Map<String, Object> get(@PathVariable long id) {
        if (id != 1L) {
            throw new NotFoundException("User " + id + " not found");
        }
        return Map.of("id", 1, "name", "Alice");
    }
}
'''
task("validation_advice", "Validation DTO and global exception advice", 2, COMMON + r'''
A controller `com.example.demo.web.UserController` already exists (shown below) and depends on two classes you must write. Write exactly these three files:

1. `com.example.demo.dto.UserRequest` (src/main/java/com/example/demo/dto/UserRequest.java): a Java `record UserRequest(String name, String email, Integer age)` (component accessors `name()`, `email()`, `age()`), with Bean Validation annotations on the record components and EXACTLY these messages:
   - `name`: `@NotBlank(message = "name must not be blank")`
   - `email`: `@NotBlank(message = "email must not be blank")` and `@Email(message = "email must be valid")`
   - `age`: `@NotNull(message = "age is required")` and `@Min(value = 18, message = "age must be at least 18")`
2. `com.example.demo.exception.NotFoundException` (src/main/java/com/example/demo/exception/NotFoundException.java): `public class NotFoundException extends RuntimeException` with a public constructor `NotFoundException(String message)`.
3. `com.example.demo.web.GlobalExceptionHandler` (src/main/java/com/example/demo/web/GlobalExceptionHandler.java): a `@RestControllerAdvice` that maps:
   - `MethodArgumentNotValidException` -> HTTP 400 with JSON body
     `{"status":400,"error":"Validation Failed","errors":{"<fieldName>":"<message>", ...}}`
     where `errors` is a JSON object with one entry per invalid field (key = field name, value = that field's validation message; if a field has several violations, any one of them).
   - `NotFoundException` -> HTTP 404 with JSON body
     `{"status":404,"error":"Not Found","message":"<exception message>"}`
   Responses must have content type application/json.
''', "com.example.demo.web.GlobalExceptionHandlerTest", {J + "web/UserController.java": UC}, {
T + "web/GlobalExceptionHandlerTest.java": r'''package com.example.demo.web;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.*;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.MediaType;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class GlobalExceptionHandlerTest {
    @Autowired MockMvc mvc;

    private org.springframework.test.web.servlet.ResultActions post(String json) throws Exception {
        return mvc.perform(org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post("/api/users")
                .contentType(MediaType.APPLICATION_JSON).content(json));
    }

    @Test void validRequestIs201() throws Exception {
        post("{\"name\":\"Bob\",\"email\":\"bob@example.com\",\"age\":30}")
            .andExpect(status().isCreated()).andExpect(jsonPath("$.name").value("Bob"))
            .andExpect(jsonPath("$.age").value(30));
    }

    @Test void blankNameOnly() throws Exception {
        post("{\"name\":\"   \",\"email\":\"bob@example.com\",\"age\":30}")
            .andExpect(status().isBadRequest())
            .andExpect(content().contentTypeCompatibleWith(MediaType.APPLICATION_JSON))
            .andExpect(jsonPath("$.status").value(400))
            .andExpect(jsonPath("$.error").value("Validation Failed"))
            .andExpect(jsonPath("$.errors.name").value("name must not be blank"))
            .andExpect(jsonPath("$.errors.email").doesNotExist())
            .andExpect(jsonPath("$.errors.age").doesNotExist());
    }

    @Test void invalidEmail() throws Exception {
        post("{\"name\":\"Bob\",\"email\":\"not-an-email\",\"age\":30}")
            .andExpect(status().isBadRequest())
            .andExpect(jsonPath("$.errors.email").value("email must be valid"));
    }

    @Test void blankEmail() throws Exception {
        post("{\"name\":\"Bob\",\"email\":\"\",\"age\":30}")
            .andExpect(status().isBadRequest())
            .andExpect(jsonPath("$.errors.email").value("email must not be blank"));
    }

    @Test void ageTooLow() throws Exception {
        post("{\"name\":\"Bob\",\"email\":\"bob@example.com\",\"age\":17}")
            .andExpect(status().isBadRequest())
            .andExpect(jsonPath("$.errors.age").value("age must be at least 18"));
    }

    @Test void ageMissing() throws Exception {
        post("{\"name\":\"Bob\",\"email\":\"bob@example.com\"}")
            .andExpect(status().isBadRequest())
            .andExpect(jsonPath("$.errors.age").value("age is required"));
    }

    @Test void multipleFieldErrors() throws Exception {
        post("{\"name\":\"\",\"email\":\"bad\",\"age\":5}")
            .andExpect(status().isBadRequest())
            .andExpect(jsonPath("$.status").value(400))
            .andExpect(jsonPath("$.errors.name").value("name must not be blank"))
            .andExpect(jsonPath("$.errors.email").value("email must be valid"))
            .andExpect(jsonPath("$.errors.age").value("age must be at least 18"));
    }

    @Test void notFoundBody() throws Exception {
        mvc.perform(get("/api/users/2"))
            .andExpect(status().isNotFound())
            .andExpect(content().contentTypeCompatibleWith(MediaType.APPLICATION_JSON))
            .andExpect(jsonPath("$.status").value(404))
            .andExpect(jsonPath("$.error").value("Not Found"))
            .andExpect(jsonPath("$.message").value("User 2 not found"));
    }

    @Test void foundStillWorks() throws Exception {
        mvc.perform(get("/api/users/1")).andExpect(status().isOk()).andExpect(jsonPath("$.name").value("Alice"));
    }
}
'''}, {
J + "dto/UserRequest.java": r'''package com.example.demo.dto;

import jakarta.validation.constraints.*;

public record UserRequest(
        @NotBlank(message = "name must not be blank") String name,
        @NotBlank(message = "email must not be blank") @Email(message = "email must be valid") String email,
        @NotNull(message = "age is required") @Min(value = 18, message = "age must be at least 18") Integer age) {}
''',
J + "exception/NotFoundException.java": r'''package com.example.demo.exception;

public class NotFoundException extends RuntimeException {
    public NotFoundException(String message) { super(message); }
}
''',
J + "web/GlobalExceptionHandler.java": r'''package com.example.demo.web;

import com.example.demo.exception.NotFoundException;
import java.util.LinkedHashMap;
import java.util.Map;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.MethodArgumentNotValidException;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

@RestControllerAdvice
public class GlobalExceptionHandler {

    @ExceptionHandler(MethodArgumentNotValidException.class)
    public ResponseEntity<Map<String, Object>> handleValidation(MethodArgumentNotValidException ex) {
        Map<String, String> errors = new LinkedHashMap<>();
        ex.getBindingResult().getFieldErrors().forEach(fe -> errors.putIfAbsent(fe.getField(), fe.getDefaultMessage()));
        Map<String, Object> body = new LinkedHashMap<>();
        body.put("status", 400);
        body.put("error", "Validation Failed");
        body.put("errors", errors);
        return ResponseEntity.status(HttpStatus.BAD_REQUEST).contentType(MediaType.APPLICATION_JSON).body(body);
    }

    @ExceptionHandler(NotFoundException.class)
    public ResponseEntity<Map<String, Object>> handleNotFound(NotFoundException ex) {
        Map<String, Object> body = new LinkedHashMap<>();
        body.put("status", 404);
        body.put("error", "Not Found");
        body.put("message", ex.getMessage());
        return ResponseEntity.status(HttpStatus.NOT_FOUND).contentType(MediaType.APPLICATION_JSON).body(body);
    }
}
'''})

# ---------------------------------------------------------------- 4
task("jpa_queries", "Spring Data derived queries, JPQL aggregate, paging", 3, COMMON + r'''
Create a JPA entity and a Spring Data repository.

1. Entity `com.example.demo.model.Employee` (src/main/java/com/example/demo/model/Employee.java), public no-arg constructor (may be protected/public), plus a public constructor `Employee(String name, String department, BigDecimal salary, boolean active)`. Fields: `Long id` (generated, IDENTITY), `String name`, `String department`, `BigDecimal salary`, `boolean active`. Public getters `getId()`, `getName()`, `getDepartment()`, `getSalary()`, `isActive()` (setters optional).
2. Repository `com.example.demo.repository.EmployeeRepository extends JpaRepository<Employee, Long>` (src/main/java/com/example/demo/repository/EmployeeRepository.java) declaring EXACTLY these methods (Spring Data derived queries unless noted):
   - `List<Employee> findByDepartmentIgnoreCase(String department)` : all employees (active or not) in the department, case-insensitive.
   - `long countByDepartment(String department)` : exact-match count.
   - `boolean existsByNameIgnoreCase(String name)`.
   - `List<Employee> findByNameContainingIgnoreCase(String fragment)`.
   - `List<Employee> findBySalaryGreaterThanEqualAndActiveTrueOrderBySalaryDesc(BigDecimal minSalary)` : active employees with salary >= minSalary, highest salary first.
   - `BigDecimal totalActiveSalaryByDepartment(@Param("department") String department)` : a `@Query` with JPQL (not native) that returns the SUM of `salary` of ACTIVE employees whose department equals the parameter exactly; returns null when there are no such employees.
   - `Page<Employee> findByActiveTrue(Pageable pageable)` : active employees only, paginated and sorted according to the Pageable passed by the caller.
The repository is exercised with `@DataJpaTest`; the caller builds the `Pageable` (e.g. `PageRequest.of(0, 2, Sort.by("salary").descending())`).
''', "com.example.demo.repository.EmployeeRepositoryTest", {}, {
T + "repository/EmployeeRepositoryTest.java": r'''package com.example.demo.repository;

import static org.junit.jupiter.api.Assertions.*;

import com.example.demo.model.Employee;
import java.math.BigDecimal;
import java.util.List;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.orm.jpa.DataJpaTest;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Sort;

@DataJpaTest
class EmployeeRepositoryTest {
    @Autowired EmployeeRepository repo;

    private static BigDecimal b(String v) { return new BigDecimal(v); }

    @BeforeEach void seed() {
        repo.deleteAll();
        repo.save(new Employee("Alice Smith", "Engineering", b("5000.00"), true));
        repo.save(new Employee("Bob Jones", "Engineering", b("4000.00"), true));
        repo.save(new Employee("Carol White", "Engineering", b("6000.00"), false));
        repo.save(new Employee("Dave Brown", "Sales", b("3000.00"), true));
        repo.save(new Employee("Eve Black", "Sales", b("3500.50"), true));
        repo.save(new Employee("Frank Green", "HR", b("2500.00"), false));
        repo.flush();
    }

    @Test void findByDepartmentIgnoreCase() {
        assertEquals(3, repo.findByDepartmentIgnoreCase("engineering").size());
        assertEquals(2, repo.findByDepartmentIgnoreCase("SALES").size());
        assertEquals(0, repo.findByDepartmentIgnoreCase("Legal").size());
    }

    @Test void countByDepartmentIsExact() {
        assertEquals(3, repo.countByDepartment("Engineering"));
        assertEquals(0, repo.countByDepartment("engineering"));
    }

    @Test void existsByNameIgnoreCase() {
        assertTrue(repo.existsByNameIgnoreCase("alice smith"));
        assertFalse(repo.existsByNameIgnoreCase("alice"));
    }

    @Test void nameContaining() {
        List<Employee> r = repo.findByNameContainingIgnoreCase("O");
        assertEquals(List.of("Bob Jones", "Carol White", "Dave Brown"), r.stream().map(Employee::getName).sorted().toList());
        assertEquals(1, repo.findByNameContainingIgnoreCase("FRANK").size());
    }

    @Test void salaryAtLeastActiveOrderedDesc() {
        List<Employee> r = repo.findBySalaryGreaterThanEqualAndActiveTrueOrderBySalaryDesc(b("3500.50"));
        assertEquals(List.of("Alice Smith", "Bob Jones", "Eve Black"), r.stream().map(Employee::getName).toList());
    }

    @Test void salaryBoundaryInclusive() {
        List<Employee> r = repo.findBySalaryGreaterThanEqualAndActiveTrueOrderBySalaryDesc(b("5000.00"));
        assertEquals(1, r.size());
        assertEquals("Alice Smith", r.get(0).getName());
    }

    @Test void totalActiveSalary() {
        assertEquals(0, b("9000.00").compareTo(repo.totalActiveSalaryByDepartment("Engineering")));
        assertEquals(0, b("6500.50").compareTo(repo.totalActiveSalaryByDepartment("Sales")));
    }

    @Test void totalActiveSalaryNullWhenNone() {
        assertNull(repo.totalActiveSalaryByDepartment("HR"));
        assertNull(repo.totalActiveSalaryByDepartment("Nowhere"));
    }

    @Test void pagedSortedActiveOnly() {
        Page<Employee> p0 = repo.findByActiveTrue(PageRequest.of(0, 2, Sort.by("salary").descending()));
        assertEquals(4, p0.getTotalElements());
        assertEquals(2, p0.getTotalPages());
        assertEquals(List.of("Alice Smith", "Bob Jones"), p0.getContent().stream().map(Employee::getName).toList());
        Page<Employee> p1 = repo.findByActiveTrue(PageRequest.of(1, 2, Sort.by("salary").descending()));
        assertEquals(List.of("Eve Black", "Dave Brown"), p1.getContent().stream().map(Employee::getName).toList());
        Page<Employee> asc = repo.findByActiveTrue(PageRequest.of(0, 3, Sort.by("name")));
        assertEquals(List.of("Alice Smith", "Bob Jones", "Dave Brown"), asc.getContent().stream().map(Employee::getName).toList());
    }

    @Test void savedEntityGetsId() {
        Employee e = repo.save(new Employee("Zed", "Ops", b("1.00"), true));
        assertNotNull(e.getId());
        assertTrue(e.isActive());
        assertEquals("Ops", repo.findById(e.getId()).orElseThrow().getDepartment());
    }
}
'''}, {
J + "model/Employee.java": r'''package com.example.demo.model;

import jakarta.persistence.*;
import java.math.BigDecimal;

@Entity
public class Employee {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;
    private String name;
    private String department;
    private BigDecimal salary;
    private boolean active;

    public Employee() {}
    public Employee(String name, String department, BigDecimal salary, boolean active) {
        this.name = name; this.department = department; this.salary = salary; this.active = active;
    }
    public Long getId() { return id; }
    public String getName() { return name; }
    public String getDepartment() { return department; }
    public BigDecimal getSalary() { return salary; }
    public boolean isActive() { return active; }
}
''',
J + "repository/EmployeeRepository.java": r'''package com.example.demo.repository;

import com.example.demo.model.Employee;
import java.math.BigDecimal;
import java.util.List;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

public interface EmployeeRepository extends JpaRepository<Employee, Long> {
    List<Employee> findByDepartmentIgnoreCase(String department);

    long countByDepartment(String department);

    boolean existsByNameIgnoreCase(String name);

    List<Employee> findByNameContainingIgnoreCase(String fragment);

    List<Employee> findBySalaryGreaterThanEqualAndActiveTrueOrderBySalaryDesc(BigDecimal minSalary);

    @Query("select sum(e.salary) from Employee e where e.active = true and e.department = :department")
    BigDecimal totalActiveSalaryByDepartment(@Param("department") String department);

    Page<Employee> findByActiveTrue(Pageable pageable);
}
'''})

# ---------------------------------------------------------------- 5
BQ = r'''package com.example.demo.order;

import java.util.List;

public record QuoteRequest(List<Line> lines) {
    public record Line(String sku, int quantity) {}
}
'''
BR = r'''package com.example.demo.order;

import java.math.BigDecimal;

public record QuoteResponse(BigDecimal subtotal, BigDecimal discount, BigDecimal total) {}
'''
BS = r'''package com.example.demo.order;

import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.Map;
import org.springframework.stereotype.Service;

@Service
public class OrderService {
    private static final Map<String, BigDecimal> PRICES = Map.of(
            "A1", new BigDecimal("19.99"),
            "B2", new BigDecimal("5.50"),
            "C3", new BigDecimal("100.00"),
            "D4", new BigDecimal("0.335"));

    public QuoteResponse quote(QuoteRequest request) {
        BigDecimal subtotal = BigDecimal.ZERO;
        for (int i = 1; i < request.lines().size(); i++) {
            QuoteRequest.Line line = request.lines().get(i);
            BigDecimal price = PRICES.get(line.sku());
            subtotal = subtotal.add(price.multiply(BigDecimal.valueOf(line.quantity())));
        }
        subtotal = subtotal.setScale(2, RoundingMode.DOWN);
        BigDecimal discount = BigDecimal.ZERO.setScale(2);
        if (subtotal.compareTo(new BigDecimal("100.00")) > 0) {
            discount = subtotal.multiply(new BigDecimal("0.10")).setScale(2, RoundingMode.DOWN);
        }
        BigDecimal total = subtotal.subtract(discount);
        return new QuoteResponse(subtotal, discount, total);
    }
}
'''
BC = r'''package com.example.demo.order;

import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/api/orders")
public class OrderController {
    private final OrderService service;

    public OrderController(OrderService service) { this.service = service; }

    @PostMapping("/quote")
    @ResponseStatus(HttpStatus.CREATED)
    public QuoteResponse quote(@RequestBody QuoteRequest request) {
        return service.quote(request);
    }
}
'''
bugfix_given = {J + "order/QuoteRequest.java": BQ, J + "order/QuoteResponse.java": BR,
                J + "order/OrderService.java": BS, J + "order/OrderController.java": BC}
task("bugfix_orders", "Fix a buggy order quote controller and service", 3, COMMON + r'''
The existing code below implements `POST /api/orders/quote`, which prices an order. It has several bugs. Fix them so it follows this specification, and return the corrected FULL files for every file you change (you may also resend unchanged files). Keep the same class names, packages and JSON field names.

Specification:
- Request JSON: `{"lines":[{"sku":"A1","quantity":2}, ...]}`.
- Catalog (sku -> unit price): `A1` = 19.99, `B2` = 5.50, `C3` = 100.00, `D4` = 0.335.
- ALL lines are priced (every line counts, including the first one).
- `subtotal` = sum of (unit price x quantity) over all lines, rounded to 2 decimals with HALF_UP.
- `discount` = 10% of the subtotal, rounded to 2 decimals with HALF_UP, but only if subtotal >= 100.00 (100.00 itself qualifies); otherwise 0.00.
- `total` = subtotal - discount.
- Successful response: HTTP 200 (not 201) with JSON `{"subtotal":..., "discount":..., "total":...}` as numbers.
- A sku that is not in the catalog -> HTTP 404 (not 500).
- `lines` missing/null/empty, or any line with `quantity` < 1 or a null/blank `sku` -> HTTP 400.
- Error responses need no particular body, only the status code.
''', "com.example.demo.order.OrderControllerTest", bugfix_given, {
T + "order/OrderControllerTest.java": r'''package com.example.demo.order;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.*;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.MediaType;
import org.springframework.test.web.servlet.ResultActions;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class OrderControllerTest {
    @Autowired MockMvc mvc;

    private ResultActions quote(String json) throws Exception {
        return mvc.perform(post("/api/orders/quote").contentType(MediaType.APPLICATION_JSON).content(json));
    }

    @Test void singleLine() throws Exception {
        quote("{\"lines\":[{\"sku\":\"A1\",\"quantity\":2}]}").andExpect(status().isOk())
            .andExpect(jsonPath("$.subtotal").value(39.98))
            .andExpect(jsonPath("$.discount").value(0.0))
            .andExpect(jsonPath("$.total").value(39.98));
    }

    @Test void firstLineIsCounted() throws Exception {
        quote("{\"lines\":[{\"sku\":\"A1\",\"quantity\":1},{\"sku\":\"B2\",\"quantity\":2}]}").andExpect(status().isOk())
            .andExpect(jsonPath("$.subtotal").value(30.99))
            .andExpect(jsonPath("$.total").value(30.99));
    }

    @Test void discountBoundaryInclusive() throws Exception {
        quote("{\"lines\":[{\"sku\":\"C3\",\"quantity\":1}]}").andExpect(status().isOk())
            .andExpect(jsonPath("$.subtotal").value(100.0))
            .andExpect(jsonPath("$.discount").value(10.0))
            .andExpect(jsonPath("$.total").value(90.0));
    }

    @Test void justBelowDiscount() throws Exception {
        quote("{\"lines\":[{\"sku\":\"A1\",\"quantity\":5}]}").andExpect(status().isOk())
            .andExpect(jsonPath("$.subtotal").value(99.95))
            .andExpect(jsonPath("$.discount").value(0.0))
            .andExpect(jsonPath("$.total").value(99.95));
    }

    @Test void discountRoundsHalfUp() throws Exception {
        quote("{\"lines\":[{\"sku\":\"A1\",\"quantity\":6}]}").andExpect(status().isOk())
            .andExpect(jsonPath("$.subtotal").value(119.94))
            .andExpect(jsonPath("$.discount").value(11.99))
            .andExpect(jsonPath("$.total").value(107.95));
        quote("{\"lines\":[{\"sku\":\"C3\",\"quantity\":1},{\"sku\":\"B2\",\"quantity\":1},{\"sku\":\"D4\",\"quantity\":0}]}")
            .andExpect(status().isBadRequest());
        quote("{\"lines\":[{\"sku\":\"C3\",\"quantity\":1},{\"sku\":\"B2\",\"quantity\":1}]}").andExpect(status().isOk())
            .andExpect(jsonPath("$.subtotal").value(105.5))
            .andExpect(jsonPath("$.discount").value(10.55))
            .andExpect(jsonPath("$.total").value(94.95));
    }

    @Test void subtotalRoundsHalfUp() throws Exception {
        quote("{\"lines\":[{\"sku\":\"D4\",\"quantity\":1}]}").andExpect(status().isOk())
            .andExpect(jsonPath("$.subtotal").value(0.34))
            .andExpect(jsonPath("$.total").value(0.34));
    }

    @Test void subtotalRoundsAfterSummingAllLines() throws Exception {
        // 0.335 * 3 = 1.005 -> 1.01 (HALF_UP on the exact sum)
        quote("{\"lines\":[{\"sku\":\"D4\",\"quantity\":3}]}").andExpect(status().isOk())
            .andExpect(jsonPath("$.subtotal").value(1.01));
    }

    @Test void unknownSkuIs404() throws Exception {
        quote("{\"lines\":[{\"sku\":\"ZZZ\",\"quantity\":1}]}").andExpect(status().isNotFound());
        quote("{\"lines\":[{\"sku\":\"A1\",\"quantity\":1},{\"sku\":\"ZZZ\",\"quantity\":1}]}").andExpect(status().isNotFound());
    }

    @Test void emptyLinesIs400() throws Exception {
        quote("{\"lines\":[]}").andExpect(status().isBadRequest());
        quote("{}").andExpect(status().isBadRequest());
    }

    @Test void badQuantityIs400() throws Exception {
        quote("{\"lines\":[{\"sku\":\"A1\",\"quantity\":0}]}").andExpect(status().isBadRequest());
        quote("{\"lines\":[{\"sku\":\"A1\",\"quantity\":-3}]}").andExpect(status().isBadRequest());
    }

    @Test void blankSkuIs400() throws Exception {
        quote("{\"lines\":[{\"sku\":\" \",\"quantity\":1}]}").andExpect(status().isBadRequest());
        quote("{\"lines\":[{\"quantity\":1}]}").andExpect(status().isBadRequest());
    }
}
'''}, {
J + "order/OrderService.java": r'''package com.example.demo.order;

import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.Map;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.web.server.ResponseStatusException;

@Service
public class OrderService {
    private static final Map<String, BigDecimal> PRICES = Map.of(
            "A1", new BigDecimal("19.99"),
            "B2", new BigDecimal("5.50"),
            "C3", new BigDecimal("100.00"),
            "D4", new BigDecimal("0.335"));

    public QuoteResponse quote(QuoteRequest request) {
        if (request == null || request.lines() == null || request.lines().isEmpty()) {
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "lines required");
        }
        for (QuoteRequest.Line line : request.lines()) {
            if (line == null || line.sku() == null || line.sku().isBlank() || line.quantity() < 1) {
                throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "invalid line");
            }
        }
        BigDecimal subtotal = BigDecimal.ZERO;
        for (QuoteRequest.Line line : request.lines()) {
            BigDecimal price = PRICES.get(line.sku());
            if (price == null) {
                throw new ResponseStatusException(HttpStatus.NOT_FOUND, "unknown sku " + line.sku());
            }
            subtotal = subtotal.add(price.multiply(BigDecimal.valueOf(line.quantity())));
        }
        subtotal = subtotal.setScale(2, RoundingMode.HALF_UP);
        BigDecimal discount = BigDecimal.ZERO.setScale(2);
        if (subtotal.compareTo(new BigDecimal("100.00")) >= 0) {
            discount = subtotal.multiply(new BigDecimal("0.10")).setScale(2, RoundingMode.HALF_UP);
        }
        return new QuoteResponse(subtotal, discount, subtotal.subtract(discount));
    }
}
''',
J + "order/OrderController.java": r'''package com.example.demo.order;

import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/api/orders")
public class OrderController {
    private final OrderService service;

    public OrderController(OrderService service) { this.service = service; }

    @PostMapping("/quote")
    public QuoteResponse quote(@RequestBody QuoteRequest request) {
        return service.quote(request);
    }
}
'''}, given_in_prompt_intro="Existing buggy files (verbatim):")

# ---------------------------------------------------------------- 6
task("order_state_machine", "Order aggregate with status state machine", 4, COMMON + r'''
Implement an order REST API with a status state machine. Suggested layout (tests only use HTTP, so names are free, but keep the package `com.example.demo.order`): enum `OrderStatus {CREATED, PAID, SHIPPED, CANCELLED}`, JPA entity `Order` (table name must not be the reserved word `order`; use `@Table(name = "orders")`), `OrderRepository`, service, controller, exception handling.

Order JSON representation (used in all successful responses): `{"id":<number>,"customer":"<string>","amount":<number>,"status":"CREATED|PAID|SHIPPED|CANCELLED"}`.

Endpoints:
- `POST /api/orders` body `{"customer":"alice","amount":10.50}`: `customer` must be non-blank and `amount` must be present and > 0, otherwise 400. Success: 201 with the order in status `CREATED`.
- `GET /api/orders/{id}`: 200 with the order, 404 if unknown.
- `POST /api/orders/{id}/pay`, `POST /api/orders/{id}/ship`, `POST /api/orders/{id}/cancel` (no request body): return 200 with the updated order, or 404 if the id is unknown.

Transition rules:
- pay: CREATED -> PAID. Paying an already PAID order is idempotent: 200, order stays PAID, nothing else changes. Paying SHIPPED or CANCELLED is invalid.
- ship: only PAID -> SHIPPED. Shipping from CREATED, SHIPPED or CANCELLED is invalid (including shipping an already SHIPPED order).
- cancel: CREATED -> CANCELLED and PAID -> CANCELLED. Cancelling an already CANCELLED order is idempotent (200, stays CANCELLED). Cancelling SHIPPED is invalid.
- An invalid transition leaves the stored order unchanged and returns HTTP 409 with content type application/json and body `{"error":"INVALID_TRANSITION","message":"<non-empty text>","currentStatus":"<the order's unchanged current status>"}`.
- State changes must be persisted (a subsequent GET shows the new status).
''', "com.example.demo.order.OrderStateMachineTest", {}, {
T + "order/OrderStateMachineTest.java": r'''package com.example.demo.order;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.*;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

import com.jayway.jsonpath.JsonPath;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.MediaType;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.ResultActions;

@SpringBootTest
@AutoConfigureMockMvc
class OrderStateMachineTest {
    @Autowired MockMvc mvc;

    private long create() throws Exception {
        String body = mvc.perform(post("/api/orders").contentType(MediaType.APPLICATION_JSON)
                .content("{\"customer\":\"alice\",\"amount\":10.50}"))
            .andExpect(status().isCreated()).andReturn().getResponse().getContentAsString();
        return ((Number) JsonPath.read(body, "$.id")).longValue();
    }
    private ResultActions act(long id, String action) throws Exception { return mvc.perform(post("/api/orders/" + id + "/" + action)); }
    private void ok(long id, String action, String expected) throws Exception {
        act(id, action).andExpect(status().isOk()).andExpect(jsonPath("$.id").value(id)).andExpect(jsonPath("$.status").value(expected));
        mvc.perform(get("/api/orders/" + id)).andExpect(status().isOk()).andExpect(jsonPath("$.status").value(expected));
    }
    private void conflict(long id, String action, String current) throws Exception {
        act(id, action).andExpect(status().isConflict())
            .andExpect(content().contentTypeCompatibleWith(MediaType.APPLICATION_JSON))
            .andExpect(jsonPath("$.error").value("INVALID_TRANSITION"))
            .andExpect(jsonPath("$.message").isNotEmpty())
            .andExpect(jsonPath("$.currentStatus").value(current));
        mvc.perform(get("/api/orders/" + id)).andExpect(jsonPath("$.status").value(current));
    }

    @Test void createShape() throws Exception {
        mvc.perform(post("/api/orders").contentType(MediaType.APPLICATION_JSON)
                .content("{\"customer\":\"alice\",\"amount\":10.50}"))
            .andExpect(status().isCreated()).andExpect(jsonPath("$.id").isNumber())
            .andExpect(jsonPath("$.customer").value("alice")).andExpect(jsonPath("$.amount").value(10.5))
            .andExpect(jsonPath("$.status").value("CREATED"));
    }

    @Test void createValidation() throws Exception {
        for (String bad : new String[]{"{\"customer\":\"\",\"amount\":5}", "{\"amount\":5}", "{\"customer\":\"a\"}",
                "{\"customer\":\"a\",\"amount\":0}", "{\"customer\":\"a\",\"amount\":-2}"}) {
            mvc.perform(post("/api/orders").contentType(MediaType.APPLICATION_JSON).content(bad)).andExpect(status().isBadRequest());
        }
    }

    @Test void getUnknownIs404() throws Exception {
        mvc.perform(get("/api/orders/987654")).andExpect(status().isNotFound());
        for (String a : new String[]{"pay", "ship", "cancel"}) act(987654, a).andExpect(status().isNotFound());
    }

    @Test void happyPath() throws Exception {
        long id = create();
        ok(id, "pay", "PAID");
        ok(id, "ship", "SHIPPED");
    }

    @Test void payIsIdempotent() throws Exception {
        long id = create();
        ok(id, "pay", "PAID");
        ok(id, "pay", "PAID");
        ok(id, "pay", "PAID");
    }

    @Test void shipBeforePayConflicts() throws Exception {
        long id = create();
        conflict(id, "ship", "CREATED");
        ok(id, "pay", "PAID");
    }

    @Test void shipTwiceConflicts() throws Exception {
        long id = create();
        ok(id, "pay", "PAID"); ok(id, "ship", "SHIPPED");
        conflict(id, "ship", "SHIPPED");
    }

    @Test void payAfterShipConflicts() throws Exception {
        long id = create();
        ok(id, "pay", "PAID"); ok(id, "ship", "SHIPPED");
        conflict(id, "pay", "SHIPPED");
    }

    @Test void cancelFromCreated() throws Exception {
        long id = create();
        ok(id, "cancel", "CANCELLED");
    }

    @Test void cancelFromPaid() throws Exception {
        long id = create();
        ok(id, "pay", "PAID");
        ok(id, "cancel", "CANCELLED");
    }

    @Test void cancelIsIdempotent() throws Exception {
        long id = create();
        ok(id, "cancel", "CANCELLED");
        ok(id, "cancel", "CANCELLED");
    }

    @Test void cancelShippedConflicts() throws Exception {
        long id = create();
        ok(id, "pay", "PAID"); ok(id, "ship", "SHIPPED");
        conflict(id, "cancel", "SHIPPED");
    }

    @Test void cancelledIsTerminal() throws Exception {
        long id = create();
        ok(id, "cancel", "CANCELLED");
        conflict(id, "pay", "CANCELLED");
        conflict(id, "ship", "CANCELLED");
    }

    @Test void ordersAreIndependent() throws Exception {
        long a = create(), b = create();
        ok(a, "pay", "PAID");
        mvc.perform(get("/api/orders/" + b)).andExpect(jsonPath("$.status").value("CREATED"));
    }
}
'''}, {
J + "order/OrderStatus.java": r'''package com.example.demo.order;

public enum OrderStatus { CREATED, PAID, SHIPPED, CANCELLED }
''',
J + "order/Order.java": r'''package com.example.demo.order;

import jakarta.persistence.*;
import java.math.BigDecimal;

@Entity
@Table(name = "orders")
public class Order {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;
    private String customer;
    private BigDecimal amount;
    @Enumerated(EnumType.STRING)
    private OrderStatus status = OrderStatus.CREATED;

    public Order() {}
    public Long getId() { return id; }
    public String getCustomer() { return customer; }
    public void setCustomer(String customer) { this.customer = customer; }
    public BigDecimal getAmount() { return amount; }
    public void setAmount(BigDecimal amount) { this.amount = amount; }
    public OrderStatus getStatus() { return status; }
    public void setStatus(OrderStatus status) { this.status = status; }
}
''',
J + "order/OrderRepository.java": r'''package com.example.demo.order;

import org.springframework.data.jpa.repository.JpaRepository;

public interface OrderRepository extends JpaRepository<Order, Long> {}
''',
J + "order/InvalidTransitionException.java": r'''package com.example.demo.order;

public class InvalidTransitionException extends RuntimeException {
    private final OrderStatus currentStatus;
    public InvalidTransitionException(String message, OrderStatus currentStatus) {
        super(message);
        this.currentStatus = currentStatus;
    }
    public OrderStatus getCurrentStatus() { return currentStatus; }
}
''',
J + "order/OrderService.java": r'''package com.example.demo.order;

import java.math.BigDecimal;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.server.ResponseStatusException;

@Service
public class OrderService {
    private final OrderRepository repo;

    public OrderService(OrderRepository repo) { this.repo = repo; }

    @Transactional
    public Order create(String customer, BigDecimal amount) {
        Order o = new Order();
        o.setCustomer(customer);
        o.setAmount(amount);
        o.setStatus(OrderStatus.CREATED);
        return repo.save(o);
    }

    @Transactional(readOnly = true)
    public Order get(Long id) {
        return repo.findById(id).orElseThrow(() -> new ResponseStatusException(HttpStatus.NOT_FOUND));
    }

    @Transactional
    public Order pay(Long id) {
        Order o = get(id);
        switch (o.getStatus()) {
            case CREATED -> o.setStatus(OrderStatus.PAID);
            case PAID -> { }
            default -> throw new InvalidTransitionException("Cannot pay order in status " + o.getStatus(), o.getStatus());
        }
        return o;
    }

    @Transactional
    public Order ship(Long id) {
        Order o = get(id);
        if (o.getStatus() != OrderStatus.PAID) {
            throw new InvalidTransitionException("Cannot ship order in status " + o.getStatus(), o.getStatus());
        }
        o.setStatus(OrderStatus.SHIPPED);
        return o;
    }

    @Transactional
    public Order cancel(Long id) {
        Order o = get(id);
        switch (o.getStatus()) {
            case CREATED, PAID -> o.setStatus(OrderStatus.CANCELLED);
            case CANCELLED -> { }
            default -> throw new InvalidTransitionException("Cannot cancel order in status " + o.getStatus(), o.getStatus());
        }
        return o;
    }
}
''',
J + "order/OrderController.java": r'''package com.example.demo.order;

import jakarta.validation.Valid;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Positive;
import java.math.BigDecimal;
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/api/orders")
public class OrderController {
    public record CreateOrderRequest(@NotBlank String customer, @NotNull @Positive BigDecimal amount) {}

    private final OrderService service;

    public OrderController(OrderService service) { this.service = service; }

    @PostMapping
    @ResponseStatus(HttpStatus.CREATED)
    public Order create(@Valid @RequestBody CreateOrderRequest req) { return service.create(req.customer(), req.amount()); }

    @GetMapping("/{id}")
    public Order get(@PathVariable Long id) { return service.get(id); }

    @PostMapping("/{id}/pay")
    public Order pay(@PathVariable Long id) { return service.pay(id); }

    @PostMapping("/{id}/ship")
    public Order ship(@PathVariable Long id) { return service.ship(id); }

    @PostMapping("/{id}/cancel")
    public Order cancel(@PathVariable Long id) { return service.cancel(id); }
}
''',
J + "order/OrderExceptionHandler.java": r'''package com.example.demo.order;

import java.util.LinkedHashMap;
import java.util.Map;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

@RestControllerAdvice
public class OrderExceptionHandler {
    @ExceptionHandler(InvalidTransitionException.class)
    public ResponseEntity<Map<String, Object>> conflict(InvalidTransitionException ex) {
        Map<String, Object> body = new LinkedHashMap<>();
        body.put("error", "INVALID_TRANSITION");
        body.put("message", ex.getMessage());
        body.put("currentStatus", ex.getCurrentStatus().name());
        return ResponseEntity.status(HttpStatus.CONFLICT).contentType(MediaType.APPLICATION_JSON).body(body);
    }
}
'''})

# ---------------------------------------------------------------- 7
task("inventory_concurrency", "Thread-safe stock reservation service", 5, COMMON + r'''
Implement a thread-safe inventory service backed by JPA/H2, in package `com.example.demo.inventory`.

Required public API (tests call only these, from many plain threads outside any transaction):

- `com.example.demo.inventory.StockService` (a Spring `@Service` bean) with methods:
  - `void createItem(String sku, int quantity)` : creates a stock item. `quantity` must be >= 0 and `sku` non-blank, otherwise `IllegalArgumentException`; creating a sku that already exists -> `IllegalArgumentException`.
  - `int getQuantity(String sku)` : current stock; unknown sku -> `IllegalArgumentException`.
  - `void reserve(String sku, int qty)` : atomically decreases stock by `qty`. `qty` must be > 0 else `IllegalArgumentException`; unknown sku -> `IllegalArgumentException`; if the current stock is lower than `qty` -> throws `com.example.demo.inventory.InsufficientStockException` and the stock is unchanged.
  - `void release(String sku, int qty)` : increases stock by `qty` (`qty` > 0 else `IllegalArgumentException`; unknown sku -> `IllegalArgumentException`).
- `com.example.demo.inventory.InsufficientStockException extends RuntimeException` (unchecked; public constructor taking a String message).
- Supporting classes are up to you (e.g. entity `StockItem` with a unique `sku` and an int `quantity`, and a Spring Data repository), using `@Transactional`. 

Concurrency requirements: under heavy parallel use (dozens of threads calling `reserve`/`release` on the same sku at the same time) there must be no overselling and no lost updates: exactly as many reservations succeed as stock allows, every other `reserve` fails with `InsufficientStockException`, and the final quantity equals initial - successful reservations + releases. `reserve` and `release` must never leak any other exception type (for example `OptimisticLockingFailureException`, lock timeouts or `ObjectOptimisticLockingFailureException`) to the caller under contention: if you use JPA optimistic locking (`@Version`) you must retry internally; the simplest robust option is a single atomic conditional update query, e.g. `update StockItem s set s.quantity = s.quantity - :qty where s.sku = :sku and s.quantity >= :qty` (with `@Modifying`) and checking the number of affected rows.
''', "com.example.demo.inventory.StockServiceConcurrencyTest", {}, {
T + "inventory/StockServiceConcurrencyTest.java": r'''package com.example.demo.inventory;

import static org.junit.jupiter.api.Assertions.*;

import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.*;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest
class StockServiceConcurrencyTest {
    @Autowired StockService stock;

    @Test void basicSemantics() {
        stock.createItem("basic", 5);
        assertEquals(5, stock.getQuantity("basic"));
        stock.reserve("basic", 2);
        assertEquals(3, stock.getQuantity("basic"));
        assertThrows(InsufficientStockException.class, () -> stock.reserve("basic", 4));
        assertEquals(3, stock.getQuantity("basic"));
        stock.release("basic", 10);
        assertEquals(13, stock.getQuantity("basic"));
        stock.reserve("basic", 13);
        assertEquals(0, stock.getQuantity("basic"));
        assertThrows(InsufficientStockException.class, () -> stock.reserve("basic", 1));
    }

    @Test void invalidArguments() {
        stock.createItem("args", 1);
        assertThrows(IllegalArgumentException.class, () -> stock.createItem("args", 1));
        assertThrows(IllegalArgumentException.class, () -> stock.createItem("neg", -1));
        assertThrows(IllegalArgumentException.class, () -> stock.reserve("nope", 1));
        assertThrows(IllegalArgumentException.class, () -> stock.release("nope", 1));
        assertThrows(IllegalArgumentException.class, () -> stock.getQuantity("nope"));
        assertThrows(IllegalArgumentException.class, () -> stock.reserve("args", 0));
        assertThrows(IllegalArgumentException.class, () -> stock.reserve("args", -1));
        assertThrows(IllegalArgumentException.class, () -> stock.release("args", 0));
        assertEquals(1, stock.getQuantity("args"));
    }

    @Test void insufficientStockIsUnchecked() {
        assertTrue(RuntimeException.class.isAssignableFrom(InsufficientStockException.class));
    }

    @Test void noOverselling() throws Exception {
        final int initial = 100, attempts = 300, threads = 32;
        stock.createItem("hot", initial);
        ExecutorService pool = Executors.newFixedThreadPool(threads);
        CountDownLatch start = new CountDownLatch(1);
        AtomicInteger ok = new AtomicInteger(), insufficient = new AtomicInteger();
        List<Throwable> other = new CopyOnWriteArrayList<>();
        List<Future<?>> fs = new ArrayList<>();
        for (int i = 0; i < attempts; i++) {
            fs.add(pool.submit(() -> {
                try {
                    start.await();
                    stock.reserve("hot", 1);
                    ok.incrementAndGet();
                } catch (InsufficientStockException e) {
                    insufficient.incrementAndGet();
                } catch (Throwable t) {
                    other.add(t);
                }
            }));
        }
        start.countDown();
        for (Future<?> f : fs) f.get(60, TimeUnit.SECONDS);
        pool.shutdown();
        assertTrue(other.isEmpty(), "unexpected exceptions: " + other);
        assertEquals(initial, ok.get());
        assertEquals(attempts - initial, insufficient.get());
        assertEquals(0, stock.getQuantity("hot"));
    }

    @Test void mixedReserveAndReleaseNoLostUpdates() throws Exception {
        final int threads = 24;
        stock.createItem("mix", 1000);
        ExecutorService pool = Executors.newFixedThreadPool(threads);
        CountDownLatch start = new CountDownLatch(1);
        List<Throwable> errors = new CopyOnWriteArrayList<>();
        List<Future<?>> fs = new ArrayList<>();
        for (int i = 0; i < 150; i++) {
            fs.add(pool.submit(() -> { try { start.await(); stock.reserve("mix", 2); } catch (Throwable t) { errors.add(t); } }));
            fs.add(pool.submit(() -> { try { start.await(); stock.release("mix", 1); } catch (Throwable t) { errors.add(t); } }));
        }
        start.countDown();
        for (Future<?> f : fs) f.get(60, TimeUnit.SECONDS);
        pool.shutdown();
        assertTrue(errors.isEmpty(), "unexpected exceptions: " + errors);
        assertEquals(1000 - 300 + 150, stock.getQuantity("mix"));
    }

    @Test void largeReservationsNeverPartiallyApply() throws Exception {
        stock.createItem("big", 10);
        ExecutorService pool = Executors.newFixedThreadPool(16);
        CountDownLatch start = new CountDownLatch(1);
        AtomicInteger ok = new AtomicInteger(), insufficient = new AtomicInteger();
        List<Throwable> other = new CopyOnWriteArrayList<>();
        List<Future<?>> fs = new ArrayList<>();
        for (int i = 0; i < 40; i++) {
            fs.add(pool.submit(() -> {
                try { start.await(); stock.reserve("big", 3); ok.incrementAndGet(); }
                catch (InsufficientStockException e) { insufficient.incrementAndGet(); }
                catch (Throwable t) { other.add(t); }
            }));
        }
        start.countDown();
        for (Future<?> f : fs) f.get(60, TimeUnit.SECONDS);
        pool.shutdown();
        assertTrue(other.isEmpty(), "unexpected exceptions: " + other);
        assertEquals(3, ok.get());
        assertEquals(37, insufficient.get());
        assertEquals(1, stock.getQuantity("big"));
    }
}
'''}, {
J + "inventory/InsufficientStockException.java": r'''package com.example.demo.inventory;

public class InsufficientStockException extends RuntimeException {
    public InsufficientStockException(String message) { super(message); }
}
''',
J + "inventory/StockItem.java": r'''package com.example.demo.inventory;

import jakarta.persistence.*;

@Entity
public class StockItem {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;
    @Column(unique = true, nullable = false)
    private String sku;
    private int quantity;

    public StockItem() {}
    public StockItem(String sku, int quantity) { this.sku = sku; this.quantity = quantity; }
    public Long getId() { return id; }
    public String getSku() { return sku; }
    public int getQuantity() { return quantity; }
}
''',
J + "inventory/StockItemRepository.java": r'''package com.example.demo.inventory;

import java.util.Optional;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Modifying;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

public interface StockItemRepository extends JpaRepository<StockItem, Long> {
    boolean existsBySku(String sku);

    @Query("select s.quantity from StockItem s where s.sku = :sku")
    Optional<Integer> findQuantityBySku(@Param("sku") String sku);

    @Modifying
    @Query("update StockItem s set s.quantity = s.quantity - :qty where s.sku = :sku and s.quantity >= :qty")
    int decrementIfAvailable(@Param("sku") String sku, @Param("qty") int qty);

    @Modifying
    @Query("update StockItem s set s.quantity = s.quantity + :qty where s.sku = :sku")
    int increment(@Param("sku") String sku, @Param("qty") int qty);
}
''',
J + "inventory/StockService.java": r'''package com.example.demo.inventory;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class StockService {
    private final StockItemRepository repo;

    public StockService(StockItemRepository repo) { this.repo = repo; }

    @Transactional
    public void createItem(String sku, int quantity) {
        if (sku == null || sku.isBlank() || quantity < 0) throw new IllegalArgumentException("invalid item");
        if (repo.existsBySku(sku)) throw new IllegalArgumentException("duplicate sku " + sku);
        repo.saveAndFlush(new StockItem(sku, quantity));
    }

    @Transactional(readOnly = true)
    public int getQuantity(String sku) {
        return repo.findQuantityBySku(sku).orElseThrow(() -> new IllegalArgumentException("unknown sku " + sku));
    }

    @Transactional
    public void reserve(String sku, int qty) {
        if (qty <= 0) throw new IllegalArgumentException("qty must be > 0");
        if (repo.decrementIfAvailable(sku, qty) == 0) {
            if (!repo.existsBySku(sku)) throw new IllegalArgumentException("unknown sku " + sku);
            throw new InsufficientStockException("insufficient stock for " + sku);
        }
    }

    @Transactional
    public void release(String sku, int qty) {
        if (qty <= 0) throw new IllegalArgumentException("qty must be > 0");
        if (repo.increment(sku, qty) == 0) throw new IllegalArgumentException("unknown sku " + sku);
    }
}
'''})

for t in TASKS:
    d = os.path.join(HERE, "tasks", t["id"])
    os.makedirs(d, exist_ok=True)
    with open(os.path.join(d, "task.json"), "w") as f:
        json.dump(t, f, indent=2, ensure_ascii=False)
print("wrote", len(TASKS), "tasks")
