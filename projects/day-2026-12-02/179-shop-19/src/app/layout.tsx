import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "러닝 용품 상점",
  description: "스포츠 용품과 사용 후기를 소개하고, 용품 사진을 파일로 업로드할 수 있다. 방문자가 상품에 좋아요를 누를 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
