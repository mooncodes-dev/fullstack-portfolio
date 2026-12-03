import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "변호사의 자기소개 페이지",
  description: "변호사 경력과 법률 상담 사례를 소개하고, 분야별로 사례를 검색할 수 있다. 방문자가 사례에 좋아요를 누를 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
