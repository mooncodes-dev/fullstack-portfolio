import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "유부초밥 레시피 사이트",
  description: "유부초밥과 속재료를 소개하고, 초밥 사진을 파일로 업로드할 수 있다. 방문자가 레시피에 좋아요를 누를 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
