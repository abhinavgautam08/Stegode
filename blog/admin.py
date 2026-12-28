from django.contrib import admin
from .models import BlogPost, Comment

class CommentInline(admin.TabularInline):
    model = Comment
    extra = 0

class BlogPostAdmin(admin.ModelAdmin):
    list_display = ('title', 'author', 'created_at', 'ip_address', 'location')
    list_filter = ('created_at',)
    search_fields = ('title', 'content', 'author__username', 'ip_address', 'location')
    prepopulated_fields = {'slug': ('title',)}
    readonly_fields = ('ip_address', 'location')
    inlines = [CommentInline]
    
    actions = ['delete_selected_posts']
    
    def delete_selected_posts(self, request, queryset):
        for post in queryset:
            post.delete()
        self.message_user(request, f"{queryset.count()} posts have been deleted.")
    delete_selected_posts.short_description = "Delete selected posts"

class CommentAdmin(admin.ModelAdmin):
    list_display = ('post', 'author', 'created_at')
    list_filter = ('created_at',)
    search_fields = ('content', 'author__username', 'post__title')

admin.site.register(BlogPost, BlogPostAdmin)
admin.site.register(Comment, CommentAdmin)
