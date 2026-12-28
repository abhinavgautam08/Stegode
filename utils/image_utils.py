from PIL import Image
from io import BytesIO
import os
from django.core.files.base import ContentFile

def convert_to_webp(image_field):
    """
    Convert an image to WebP format
    
    Args:
        image_field: A Django ImageField instance with an image
        
    Returns:
        The same ImageField instance with the image converted to WebP
    """
    if not image_field:
        return image_field
    
    # Check if the file exists and is accessible
    try:
        # Skip conversion if it's already a WebP image
        if image_field.name.lower().endswith('.webp'):
            return image_field
            
        # Skip conversion for default images
        if 'default' in image_field.name.lower():
            return image_field
            
        # Open the image using PIL
        img = Image.open(image_field)
        
        # Get the original filename and create a new filename with .webp extension
        original_filename = os.path.splitext(os.path.basename(image_field.name))[0]
        webp_filename = f"{original_filename}.webp"
        
        # Create a BytesIO object to store the WebP image
        webp_io = BytesIO()
        
        # Convert the image to WebP format with 85% quality (good balance between quality and size)
        img.save(webp_io, 'WEBP', quality=85)
        webp_io.seek(0)
        
        # Save the WebP image to the ImageField
        image_field.save(
            webp_filename,
            ContentFile(webp_io.read()),
            save=False  # Don't save the model yet, just the field
        )
    except Exception as e:
        # If there's an error, just return the original image field
        print(f"Error converting image to WebP: {e}")
        
    return image_field
