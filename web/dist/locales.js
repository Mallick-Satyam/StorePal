const labels = {
    "bn-IN": ["কোন পণ্য?", "কতটি?", "প্রতি বাক্সে কত প্যাকেট?", "নগদ না ইউপিআই?", "সংরক্ষণ করবেন?", "সংরক্ষণ হয়েছে।", "আজকের বিক্রি", "নগদ", "ইউপিআই", "পুনরায় অর্ডার করুন"],
    "pa-IN": ["ਕਿਹੜਾ ਸਮਾਨ?", "ਕਿੰਨੇ?", "ਹਰ ਡੱਬੇ ਵਿੱਚ ਕਿੰਨੇ ਪੈਕੇਟ?", "ਨਕਦ ਜਾਂ ਯੂਪੀਆਈ?", "ਕੀ ਸੇਵ ਕਰੀਏ?", "ਐਂਟਰੀ ਸੇਵ ਹੋ ਗਈ।", "ਅੱਜ ਦੀ ਵਿਕਰੀ", "ਨਕਦ", "ਯੂਪੀਆਈ", "ਮੁੜ ਮੰਗਵਾਓ"],
    "te-IN": ["ఏ వస్తువు?", "ఎన్ని?", "ఒక్కో బాక్సులో ఎన్ని ప్యాకెట్లు?", "నగదు లేదా యూపీఐ?", "సేవ్ చేయాలా?", "నమోదు సేవ్ అయింది.", "ఈరోజు అమ్మకాలు", "నగదు", "యూపీఐ", "మళ్లీ ఆర్డర్ చేయండి"],
    "kn-IN": ["ಯಾವ ವಸ್ತು?", "ಎಷ್ಟು?", "ಪ್ರತಿ ಬಾಕ್ಸ್‌ನಲ್ಲಿ ಎಷ್ಟು ಪ್ಯಾಕೆಟ್‌ಗಳು?", "ನಗದು ಅಥವಾ ಯುಪಿಐ?", "ಉಳಿಸಬೇಕೇ?", "ದಾಖಲೆ ಉಳಿಸಲಾಗಿದೆ.", "ಇಂದಿನ ಮಾರಾಟ", "ನಗದು", "ಯುಪಿಐ", "ಮತ್ತೆ ಆರ್ಡರ್ ಮಾಡಿ"],
    "ml-IN": ["ഏത് സാധനം?", "എത്ര എണ്ണം?", "ഒരു പെട്ടിയിൽ എത്ര പാക്കറ്റ്?", "പണമോ യുപിഐയോ?", "സേവ് ചെയ്യണോ?", "രേഖ സേവ് ചെയ്തു.", "ഇന്നത്തെ വിൽപ്പന", "പണം", "യുപിഐ", "വീണ്ടും ഓർഡർ ചെയ്യുക"],
};
export function regionalReply(locale, text) {
    const words = labels[locale];
    if (!words)
        return text;
    const [product, quantity, box, payment, save, saved, today, cash, upi, stock] = words;
    const fixed = {
        "Which product?": product,
        "Which pack: ₹5 or ₹10?": product + " ₹5 / ₹10",
        "How many?": quantity,
        "How many packets in each box?": box,
        "Cash or UPI?": payment,
        "Entry saved.": saved,
    };
    if (fixed[text])
        return fixed[text];
    return text
        .replace(/^(Sale|Delivery|Customer request|Purchase draft) · (.*)\. Save\?$/, (_, _kind, details) => details + ". " + save)
        .replace(/^Recorded sales /, today + " ")
        .replace(/\bCash /, cash + " ")
        .replace(/\bUPI\b/, upi)
        .replace(/^Restock /, stock + " ");
}
