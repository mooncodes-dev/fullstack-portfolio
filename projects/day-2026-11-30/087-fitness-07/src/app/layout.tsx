import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "복싱 훈련 기록 사이트",
  description: "복싱 훈련 루틴과 기술을 기록하고, 훈련 사진을 파일로 업로드할 수 있다. 방문자가 훈련 기록에 좋아요를 누를 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
