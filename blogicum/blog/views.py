from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import Count
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from .forms import CommentForm, PostForm, UserEditForm
from .models import Category, Comment, Post

User = get_user_model()
POSTS_PER_PAGE = 10


def get_published_posts():
    posts = (
        Post.objects.select_related('category', 'location', 'author')
        .filter(
            is_published=True,
            category__is_published=True,
            pub_date__lte=timezone.now(),
        )
    )
    return with_comment_count(posts).order_by('-pub_date')


def paginate_posts(request, posts):
    paginator = Paginator(posts, POSTS_PER_PAGE)
    page_number = request.GET.get('page')
    return paginator.get_page(page_number)


def index(request):
    posts = get_published_posts().order_by('-pub_date')
    page_obj = paginate_posts(request, posts)
    context = {'page_obj': page_obj}
    return render(request, 'blog/index.html', context)


def category_posts(request, category_slug):
    category = get_object_or_404(
        Category,
        slug=category_slug,
        is_published=True,
    )
    posts = (
        get_published_posts()
        .filter(category=category)
        .order_by('-pub_date')
    )
    page_obj = paginate_posts(request, posts)
    context = {
        'category': category,
        'page_obj': page_obj,
    }
    return render(request, 'blog/category.html', context)


def profile(request, username):
    profile_user = get_object_or_404(User, username=username)
    posts = (
        Post.objects.select_related('category', 'location', 'author')
        .filter(author=profile_user)
    )
    if request.user != profile_user:
        posts = posts.filter(
            is_published=True,
            category__is_published=True,
            pub_date__lte=timezone.now(),
        )
    posts = with_comment_count(posts).order_by('-pub_date')
    paginator = Paginator(posts, POSTS_PER_PAGE)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)
    context = {
        'profile': profile_user,
        'page_obj': page_obj,
    }
    return render(request, 'blog/profile.html', context)


@login_required
def edit_profile(request):
    form = UserEditForm(request.POST or None, instance=request.user)
    if form.is_valid():
        form.save()
        return redirect('blog:profile', username=request.user.username)
    return render(request, 'blog/user.html', {'form': form})


@login_required
def create_post(request):
    form = PostForm(request.POST or None, files=request.FILES or None)
    if form.is_valid():
        post = form.save(commit=False)
        post.author = request.user
        post.save()
        return redirect('blog:profile', username=request.user.username)
    return render(request, 'blog/create.html', {'form': form})


def post_detail(request, id_post):
    post = get_object_or_404(Post, pk=id_post)
    if post.author != request.user:
        post = get_object_or_404(get_published_posts(), pk=id_post)
    context = {
        'post': post,
        'form': CommentForm(),
        'comments': post.comments.select_related('author'),
    }
    return render(request, 'blog/detail.html', context)


def edit_post(request, id_post):
    post = get_object_or_404(Post, pk=id_post)
    if post.author != request.user:
        return redirect('blog:post_detail', id_post=id_post)
    form = PostForm(
        request.POST or None,
        files=request.FILES or None,
        instance=post,
    )
    context = {'form': form}
    if form.is_valid():
        form.save()
        return redirect('blog:post_detail', id_post=id_post)
    return render(request, 'blog/create.html', context)


@login_required
def delete_post(request, id_post):
    post = get_object_or_404(Post, pk=id_post)
    if post.author != request.user:
        return redirect('blog:post_detail', id_post=id_post)
    form = PostForm(instance=post)
    if request.method == 'POST':
        post.delete()
        return redirect('blog:profile', username=request.user.username)
    return render(request, 'blog/create.html', {'form': form})


@login_required
def add_comment(request, id_post):
    post = get_object_or_404(Post, pk=id_post)
    form = CommentForm(request.POST or None)
    if form.is_valid():
        comment = form.save(commit=False)
        comment.author = request.user
        comment.post = post
        comment.save()
    return redirect('blog:post_detail', id_post=id_post)


@login_required
def edit_comment(request, id_post, comment_id):
    comment = get_object_or_404(Comment, pk=comment_id, post_id=id_post)
    if comment.author != request.user:
        return redirect('blog:post_detail', id_post=id_post)
    form = CommentForm(request.POST or None, instance=comment)
    if form.is_valid():
        form.save()
        return redirect('blog:post_detail', id_post=id_post)
    return render(
        request,
        'blog/comment.html',
        {'form': form, 'comment': comment},
    )


@login_required
def delete_comment(request, id_post, comment_id):
    comment = get_object_or_404(Comment, pk=comment_id, post_id=id_post)
    if comment.author != request.user:
        return redirect('blog:post_detail', id_post=id_post)
    if request.method == 'POST':
        comment.delete()
        return redirect('blog:post_detail', id_post=id_post)
    return render(request, 'blog/comment.html', {'comment': comment})


def with_comment_count(queryset):
    """Аннотирует queryset числом комментариев (comment_count)."""
    return queryset.annotate(comment_count=Count('comments'))
